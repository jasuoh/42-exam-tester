#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
grader.py  ·  sandboxed grading engine for ExamShell

The student's file is never imported into this process. It is executed by a
throw-away runner script in a subprocess that

  * has its own clean sys.path (it cannot import exam_bank and peek),
  * gets /dev/null on stdin (input() raises instead of hanging forever),
  * arms SIGALRM around every single call (infinite-loop proof),
  * bails out early after repeated timeouts instead of grinding through
    40 cases at `timeout` seconds each,
  * writes its verdict to a result FILE, so anything the submission prints
    can never corrupt the protocol,
  * compares type-strictly (True != 1, tuple != list), recursively.

Cases travel to that subprocess as JSON, which on its own flattens a tuple
into a list and stringifies a non-string dict key — both fatal for a
type-strict comparison, and both needed by the Rank 04/05 banks (tuples of
coordinates, adjacency dicts keyed by int). encode_value()/decode_value()
below wrap those two shapes in a tagged form so they survive the trip
unchanged; everything else passes through as plain JSON.
"""

from __future__ import annotations

import copy
import inspect
import json
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import tokenize
from typing import (
    Any,
    Callable,
    Dict,
    Iterable,
    List,
    Mapping,
    Optional,
    Protocol,
    Sequence,
    Set,
    Tuple,
)

from . import layout
from ._types import Exercise

DEFAULT_TIMEOUT = 3  # seconds per test case
DEFAULT_FUZZ = 30  # random extra tests per exercise
MAX_TIMEOUTS = 3  # consecutive timeouts before we give up


class BankError(Exception):
    """The exercise bank itself is inconsistent (an oracle blew up)."""


def _free_globals(
    func: Callable[..., Any], allow: Iterable[str] = ()
) -> List[str]:
    """Module-level names `func` depends on, other than the names in `allow`.

    A function with free globals cannot be lifted out of this module and
    spliced into the standalone sandbox runner (or an oracle-only file) — it
    would silently break the moment it runs somewhere without that global.
    """
    try:
        names = set(inspect.getclosurevars(func).globals)
    except (TypeError, ValueError):  # pragma: no cover
        return []
    return sorted(names - set(allow))


# ══════════════════════════════════════════════════════════════
#  SANDBOX RUNNER HELPERS  (real functions here, unit-testable — the exact
#  same source text is spliced into the subprocess runner below, so there
#  is only ever one implementation of the comparison logic.)
# ══════════════════════════════════════════════════════════════
def deep_eq(a: object, b: object) -> bool:
    """Type-strict, recursive equality: True is not 1, (1,) is not [1]."""
    if type(a) is bool or type(b) is bool:
        return type(a) is type(b) and a is b
    if type(a) is list and type(b) is list:
        return len(a) == len(b) and all(deep_eq(x, y) for x, y in zip(a, b))
    # Tuples need their own branch for the same reason lists do: the
    # fallback below would fall through to `a == b`, and Python's tuple
    # equality is not type-strict about what's inside ((1,) == (True,)).
    # A tuple/list mismatch still lands on the type check below.
    if type(a) is tuple and type(b) is tuple:
        return len(a) == len(b) and all(deep_eq(x, y) for x, y in zip(a, b))
    if type(a) is dict and type(b) is dict:
        if len(a) != len(b):
            return False
        for k, v in a.items():
            matched = False
            for bk, bv in b.items():
                if deep_eq(k, bk):
                    if not deep_eq(v, bv):
                        return False
                    matched = True
                    break
            if not matched:
                return False
        return True
    if type(a) is float or type(b) is float:
        return type(a) in (int, float) and type(b) in (int, float) and a == b
    if type(a) is not type(b):
        return False
    return bool(a == b)


def short_repr(value: object, limit: int = 150) -> str:
    """A repr() capped at `limit` characters. Never raises."""
    try:
        text = repr(value)
    except Exception:
        text = "<unrepresentable object>"
    return text if len(text) <= limit else text[:limit] + "…"


def decode_value(value: Any) -> Any:
    """Rebuild what encode_value() below packed for the JSON trip.

    The "__examshell__" tag is spelled out rather than pulled from a
    module constant on purpose: this function is spliced verbatim into the
    sandbox runner, where no such constant exists.
    """
    if isinstance(value, list):
        return [decode_value(item) for item in value]
    if isinstance(value, dict):
        kind = value.get("__examshell__")
        if kind == "tuple":
            return tuple(decode_value(item) for item in value["items"])
        if kind == "dict":
            return {
                decode_value(k): decode_value(v) for k, v in value["items"]
            }
        return {k: decode_value(v) for k, v in value.items()}
    return value


def encode_got(value: Any, depth: int = 0) -> Any:
    """Pack a student return value for the JSON trip back to the parent.

    Only exact built-in types round-trip as structured values; subclasses,
    non-finite floats, custom objects, and deeply nested/cyclic containers
    become an opaque raw marker carrying `short_repr(value)` so they can
    never spoof `deep_eq()` in the parent.
    """
    if depth > 64:
        return {"__examshell__": "raw", "repr": short_repr(value)}
    t = type(value)
    if value is None or t is bool or t is int or t is str:
        return value
    if t is float:
        if value == value and value - value == 0.0:
            return value
        return {"__examshell__": "raw", "repr": short_repr(value)}
    if t is list:
        out: List[Any] = []
        for item in value:
            enc = encode_got(item, depth + 1)
            if isinstance(enc, dict) and enc.get("__examshell__") == "raw":
                return {"__examshell__": "raw", "repr": short_repr(value)}
            out.append(enc)
        return out
    if t is tuple:
        items: List[Any] = []
        for item in value:
            enc = encode_got(item, depth + 1)
            if isinstance(enc, dict) and enc.get("__examshell__") == "raw":
                return {"__examshell__": "raw", "repr": short_repr(value)}
            items.append(enc)
        return {"__examshell__": "tuple", "items": items}
    if t is dict:
        pairs: List[List[Any]] = []
        for k, v in value.items():
            ek = encode_got(k, depth + 1)
            ev = encode_got(v, depth + 1)
            if (isinstance(ek, dict) and ek.get("__examshell__") == "raw") or (
                isinstance(ev, dict) and ev.get("__examshell__") == "raw"
            ):
                return {"__examshell__": "raw", "repr": short_repr(value)}
            pairs.append([ek, ev])
        return {"__examshell__": "dict", "items": pairs}
    return {"__examshell__": "raw", "repr": short_repr(value)}


for _helper, _allow in (
    (deep_eq, ("deep_eq",)),
    (short_repr, ("short_repr",)),
    (decode_value, ("decode_value",)),
    (encode_got, ("encode_got", "short_repr")),
):
    _extra = _free_globals(_helper, allow=_allow)
    if _extra:  # pragma: no cover
        raise AssertionError(
            "grader.%s must be self-contained, found: %s"
            % (_helper.__name__, _extra)
        )
_RUNNER_HELPERS_SRC = "\n\n".join(
    inspect.getsource(h)
    for h in (deep_eq, short_repr, decode_value, encode_got)
)
del _helper, _allow, _extra


def encode_value(value: Any) -> Any:
    """`value` in a form json can round-trip without losing its types.

    Plain JSON silently turns a tuple into a list and a non-string dict key
    into a string — invisible until deep_eq() rejects a correct answer for
    the wrong reason. Tuples and dicts are therefore tagged; everything
    else (numbers, strings, bools, None, lists) is left exactly as it is,
    so a bank that uses none of them produces byte-identical cases.json to
    before this existed. Parent-process only — the sandbox just decodes.
    """
    if isinstance(value, tuple):
        return {
            "__examshell__": "tuple",
            "items": [encode_value(item) for item in value],
        }
    if isinstance(value, list):
        return [encode_value(item) for item in value]
    if isinstance(value, dict):
        return {
            "__examshell__": "dict",
            "items": [
                [encode_value(k), encode_value(v)] for k, v in value.items()
            ],
        }
    return value


def json_stable(value: object) -> bool:
    """True when `value` survives the trip to the sandbox unchanged — what
    selftest() checks so a bank can never ship an expected value the
    grader could not compare faithfully."""
    try:
        round_tripped = decode_value(
            json.loads(json.dumps(encode_value(value)))
        )
    except (TypeError, ValueError):
        return False
    return deep_eq(round_tripped, value)


# ══════════════════════════════════════════════════════════════
#  RESULT TYPES
# ══════════════════════════════════════════════════════════════
FATAL_TITLES = {
    "FILE_MISSING": "File not found",
    "FORBIDDEN": "Forbidden import (Allowed functions: None)",
    "IMPORT_ERROR": "Your file cannot be imported (syntax error?)",
    "IMPORT_TIMEOUT": "Importing your file timed out (loop at module level?)",
    "NO_FUNCTION": "Required function not found",
    "NOT_CALLABLE": "That name exists but is not a function",
    "BAD_SIGNATURE": "Wrong function signature",
    "GLOBAL_TIMEOUT": "Global timeout (infinite loop?)",
    "NO_RESULT": "The sandbox produced no result",
    "BAD_RESULT": "The sandbox result was unreadable",
    # shared with c_exam/grader.py — its Report/fatal codes reuse this dict
    "COMPILE_ERROR": "Your file does not compile",
    "FORBIDDEN_MAIN": (
        "You defined main() — only the required function is allowed"
    ),
    "TIMEOUT": "Timed out (infinite loop?)",
    "BANK_ERROR": (
        "Internal error in the exercise bank "
        "(not your fault — please report this)"
    ),
    "VALGRIND_ERRORS": "valgrind found memory error(s) (--strict-valgrind)",
    "FORBIDDEN_CALL": "Forbidden call found for this exercise",
    "CRASHED": "Your program crashed",
}


# One curated or fuzzed call: (arguments, expected return value).
Test = Tuple[List[Any], Any]


class FailureLike(Protocol):
    """What a Report's failures share: this module's Failure and
    c_exam/grader.py's CFailure."""

    @property
    def args(self) -> Any: ...

    @property
    def expected(self) -> Any: ...

    @property
    def got(self) -> Any: ...

    def call(self, function: str) -> str: ...


class Failure(object):
    __slots__ = ("args", "expected", "got", "function")

    def __init__(
        self,
        args: Sequence[Any],
        expected: Any,
        got: Any,
        function: Optional[str] = None,
    ) -> None:
        self.args, self.expected, self.got = args, expected, got
        # Which function this call was made against. None for the single-
        # function exercises that are the norm; set on a multi-function
        # one (see parts_of()) so the report says which half failed.
        self.function = function

    def call(self, function: str) -> str:
        return "%s(%s)" % (
            self.function or function,
            ", ".join(repr(a) for a in self.args),
        )


class Report(object):
    def __init__(self, exercise: str, function: str) -> None:
        self.exercise = exercise
        self.function = function
        self.passed = 0
        self.total = 0
        self.failures: List[FailureLike] = []
        self.fatal = ""
        self.detail = ""
        self.warnings: List[str] = []
        self.duration = 0.0

    @property
    def ok(self) -> bool:
        return not self.fatal and self.total > 0 and self.passed == self.total

    @property
    def fatal_title(self) -> str:
        return FATAL_TITLES.get(self.fatal, self.fatal)

    def fail(self, code: str, detail: str = "") -> Report:
        self.fatal, self.detail = code, detail
        return self


# ══════════════════════════════════════════════════════════════
#  TEST BUILDING
# ══════════════════════════════════════════════════════════════
def parts_of(ex: Exercise) -> List[Exercise]:
    """The gradeable parts of an exercise, each a dict carrying its own
    "function"/"oracle"/"cases"/"fuzz".

    Almost every exercise asks for exactly one function and is its own
    single part. A few subjects ask for two (Rank 05's compress/decompress)
    — those list a "parts" key, and the exercise's own top-level keys
    mirror the first part so everything that only needs "the function this
    exercise is about" (the stub signature, the subject header, --diff's
    code panel) keeps working untouched.
    """
    parts: List[Exercise] = ex.get("parts") or [ex]
    return parts


def build_plan(
    ex_name: str,
    ex: Exercise,
    rng: Optional[random.Random],
    fuzz: int = DEFAULT_FUZZ,
) -> List[Tuple[str, List[Test]]]:
    """[(function, tests), …] — build_tests() once per part."""
    return [
        (part["function"], build_tests(ex_name, part, rng, fuzz))
        for part in parts_of(ex)
    ]


def plan_size(plan: List[Tuple[str, List[Test]]]) -> int:
    """How many test cases a plan runs in total."""
    return sum(len(tests) for _, tests in plan)


def build_tests(
    ex_name: str,
    ex: Exercise,
    rng: Optional[random.Random],
    fuzz: int = DEFAULT_FUZZ,
) -> List[Test]:
    """Curated cases + fuzz, with the expected values taken from the oracle."""
    oracle = ex["oracle"]
    tests: List[Test] = []
    seen: Set[str] = set()

    def add(args: Sequence[Any], curated: bool) -> None:
        key = repr(args)
        if key in seen:
            return
        try:
            expected = oracle(*copy.deepcopy(args))
        except Exception as exc:
            if curated:
                raise BankError(
                    "%s: oracle crashed on %r (%s: %s)"
                    % (ex_name, args, type(exc).__name__, exc)
                ) from exc
            return
        seen.add(key)
        tests.append((list(args), expected))

    for args in ex["cases"]:
        add(args, True)
    fuzz_rng = rng if rng is not None else random.Random()
    for _ in range(fuzz):
        try:
            args = ex["fuzz"](fuzz_rng)
        except Exception as exc:
            raise BankError(
                "%s: fuzzer crashed (%s: %s)"
                % (ex_name, type(exc).__name__, exc)
            ) from exc
        add(args, False)
    return tests


def _read_python_source(path: str) -> str:
    """Read a Python source file honoring PEP 263 encoding cookies, just
    like Python's own import loader."""
    with tokenize.open(path) as fh:
        return fh.read()


# ══════════════════════════════════════════════════════════════
#  STATIC CHECK  ·  imports
# ══════════════════════════════════════════════════════════════
def find_imports(path: str) -> List[Tuple[int, str]]:
    """Real import statements (and dynamic `__import__`) — strings and
    comments do not count, nor does `from __future__ import ...`: a compiler
    directive, not an import, and what makes the stub's `list[int]` hints
    load on 3.8."""
    import ast

    try:
        tree = ast.parse(_read_python_source(path), filename=path)
    except (OSError, SyntaxError, ValueError):
        return []  # the sandbox reports this properly
    found: List[Tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.append(
                (
                    node.lineno,
                    "import " + ", ".join(a.name for a in node.names),
                )
            )
        elif isinstance(node, ast.ImportFrom):
            if node.module == "__future__" and not node.level:
                continue
            found.append(
                (node.lineno, "from %s import …" % (node.module or "."))
            )
        elif (
            isinstance(node, ast.Name)
            and isinstance(node.ctx, ast.Load)
            and node.id == "__import__"
        ):
            found.append((node.lineno, "__import__(…)"))
    return sorted(found)


# ══════════════════════════════════════════════════════════════
#  STATIC CHECK  ·  forbidden calls
# ══════════════════════════════════════════════════════════════
def find_forbidden_calls(
    path: str, forbidden_names: Iterable[str]
) -> List[str]:
    """Calls or references to a banned name — direct (`sorted(x)`,
    `x.sort()`), aliased (`s = sorted`, `f = x.sort`), or via `getattr(x,
    "sort")`. Plain assignment targets (`sorted = None`) are ignored. A
    syntax error yields no findings; the sandbox reports that properly."""
    if not forbidden_names:
        return []
    import ast

    try:
        tree = ast.parse(_read_python_source(path), filename=path)
    except (OSError, SyntaxError, ValueError):
        return []
    names = set(forbidden_names)
    found: Set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name) and func.id in names:
                found.add(func.id)
            elif isinstance(func, ast.Attribute) and func.attr in names:
                found.add(func.attr)
            elif (
                isinstance(func, ast.Name)
                and func.id == "getattr"
                and len(node.args) >= 2
                and isinstance(node.args[1], ast.Constant)
                and isinstance(node.args[1].value, str)
                and node.args[1].value in names
            ):
                found.add(node.args[1].value)
        elif (
            isinstance(node, ast.Name)
            and isinstance(node.ctx, ast.Load)
            and node.id in names
        ):
            found.add(node.id)
        elif (
            isinstance(node, ast.Attribute)
            and isinstance(node.ctx, ast.Load)
            and node.attr in names
        ):
            found.add(node.attr)
    return sorted(found)


# ══════════════════════════════════════════════════════════════
#  STATIC CHECK  ·  source display (--diff's inline code panel)
# ══════════════════════════════════════════════════════════════
def extract_function_source(
    filepath: str, function_name: str
) -> Optional[str]:
    """The student's own source text for one function (its `def` line
    through its full body), for --diff's inline code panel — read via
    `ast`, the same way find_imports()/find_forbidden_calls() above
    already parse the submission. When `function_name` is defined more
    than once, the LAST top-level definition wins (matching Python's own
    redefinition semantics — that's the one that actually runs).

    Returns None on ANY failure (unreadable file, syntax error, function
    not found) rather than raising — this is a nice-to-have display, never
    something that's allowed to crash grading.
    """
    import ast

    try:
        source = _read_python_source(filepath)
        tree = ast.parse(source, filename=filepath)
    except (OSError, SyntaxError, ValueError, UnicodeDecodeError):
        return None
    match: Optional[ast.AST] = None
    for node in tree.body:
        if (
            isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == function_name
        ):
            match = node
    if match is None:
        return None
    try:
        return ast.get_source_segment(source, match)
    except Exception:
        return None


# ══════════════════════════════════════════════════════════════
#  SANDBOX RUNNER  (executed in the subprocess)
# ══════════════════════════════════════════════════════════════
RUNNER_TEMPLATE = r"""from __future__ import annotations

import builtins, contextlib, copy, importlib.util, inspect, io, json, os
import signal, sys, time

sub_path, func_name = sys.argv[1:3]
timeout, max_timeouts, deadline = (int(a) for a in sys.argv[3:6])
strict_imports = sys.argv[6] == "1"
started = time.monotonic()

# Read input cases from stdin, then detach stdin & stdout FDs so student code
# gets EOF on input() and cannot corrupt our protocol channel with os.write(1).
_raw_inputs = sys.stdin.read()
_out_fd = os.dup(1)
_devnull_r = os.open(os.devnull, os.O_RDONLY)
_devnull_w = os.open(os.devnull, os.O_WRONLY)
os.dup2(_devnull_r, 0)
os.dup2(_devnull_w, 1)
os.close(_devnull_r)
os.close(_devnull_w)
sys.stdin = open(os.devnull, "r")


class _BoundedStringIO(io.StringIO):
    def __init__(self, limit=65536):
        super().__init__()
        self._limit = limit
        self.total_chars = 0

    def write(self, s):
        if not isinstance(s, str):
            s = str(s)
        n = len(s)
        self.total_chars += n
        rem = self._limit - self.tell()
        if rem > 0:
            super().write(s[:rem])
        return n


# BaseException, like KeyboardInterrupt: a student's `except Exception:`
# must not swallow the per-test alarm and return as if nothing happened.
class Timeout(BaseException):
    pass


def _on_alarm(signum, frame):
    raise Timeout()


try:
    signal.signal(signal.SIGALRM, _on_alarm)
    HAVE_ALARM = True
except (AttributeError, ValueError):        # Windows, or not the main thread
    HAVE_ALARM = False


def alarm(seconds):
    if HAVE_ALARM:
        signal.alarm(seconds)


def finish(payload):
    data = json.dumps(payload).encode("utf-8")
    view = memoryview(data)
    written = 0
    while written < len(view):
        written += os.write(_out_fd, view[written:])
    os.close(_out_fd)
    os._exit(0)


{{HELPERS}}

cases = [decode_value(args) for args in json.loads(_raw_inputs)]
del _raw_inputs

if strict_imports:
    _real_import = builtins.__import__

    def _blocked_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name == "__future__" and level == 0:
            return _real_import(name, globals, locals, fromlist, level)
        raise ImportError("forbidden import: " + str(name))

    builtins.__import__ = _blocked_import

# ── import the submission (the import itself is timed too) ────────────
spec = importlib.util.spec_from_file_location("submission", sub_path)
if spec is None or spec.loader is None:
    finish({"fatal": "IMPORT_ERROR", "detail": "cannot load " + sub_path})
module = importlib.util.module_from_spec(spec)
noise = _BoundedStringIO()
try:
    alarm(timeout)
    with contextlib.redirect_stdout(noise), contextlib.redirect_stderr(noise):
        spec.loader.exec_module(module)
    alarm(0)
except Timeout:
    finish({"fatal": "IMPORT_TIMEOUT",
            "detail": "no result after %ds" % timeout})
except BaseException as exc:
    alarm(0)
    finish({"fatal": "IMPORT_ERROR",
            "detail": type(exc).__name__ + ": " + str(exc)[:200]})

func = getattr(module, func_name, None)
if func is None:
    names = [n for n in vars(module) if callable(getattr(module, n, None))
             and not n.startswith("_")]
    hint = ("defined instead: " + ", ".join(sorted(names)[:5])
            if names else "")
    finish({"fatal": "NO_FUNCTION", "detail": func_name + "()  " + hint})
if not callable(func):
    finish({"fatal": "NOT_CALLABLE", "detail": func_name})

signature = None
try:
    alarm(timeout)
    signature = inspect.signature(func)
    alarm(0)
except BaseException:
    alarm(0)
    signature = None
if signature is not None and cases:
    try:
        signature.bind(*cases[0])
    except TypeError:
        finish({"fatal": "BAD_SIGNATURE",
                "detail": "%s%s cannot be called with %d argument(s)"
                          % (func_name, signature, len(cases[0]))})

# ── run every case (expected values stay in the parent process) ───────
outcomes, printed, mutated, streak = [], 0, False, 0
for args in cases:
    if streak >= max_timeouts:
        outcomes.append({"err": "[skipped after %d timeouts]" % streak})
        continue
    if time.monotonic() - started > deadline:
        outcomes.append({"err": "[skipped: time budget exceeded]"})
        continue
    sent = copy.deepcopy(args)
    noise = _BoundedStringIO()
    try:
        alarm(timeout)
        with contextlib.redirect_stdout(noise), contextlib.redirect_stderr(
            noise
        ):
            got = func(*sent)
        if not deep_eq(sent, args):
            mutated = True
        encoded = encode_got(got)
        shown = short_repr(got)
        alarm(0)
        streak = 0
    except Timeout:
        streak += 1
        outcomes.append({"err": "[TIMEOUT > %ds]" % timeout})
        continue
    except BaseException as exc:
        alarm(0)
        streak = 0
        outcomes.append({"err": "[%s] %s" % (type(exc).__name__,
                                             str(exc)[:100])})
        continue
    printed += noise.total_chars
    snippet = noise.getvalue().strip()
    entry = {"val": encoded, "repr": shown}
    if got is None and snippet:
        entry["printed"] = short_repr(snippet, 40)
    outcomes.append(entry)

finish({"outcomes": outcomes, "printed": printed, "mutated": mutated})
"""

RUNNER_SRC = RUNNER_TEMPLATE.replace("{{HELPERS}}", _RUNNER_HELPERS_SRC)


def _sandbox_preexec(cpu_limit: int) -> Optional[Callable[[], None]]:
    """POSIX resource limits applied inside the sandbox child before exec."""
    if os.name != "posix":
        return None
    try:
        import resource
    except ImportError:  # pragma: no cover
        return None

    def _apply() -> None:
        for res, cap in (
            (resource.RLIMIT_CPU, cpu_limit),
            (resource.RLIMIT_FSIZE, 16 * 1024 * 1024),
            (resource.RLIMIT_NOFILE, 256),
        ):
            try:
                soft, hard = resource.getrlimit(res)
                if hard == resource.RLIM_INFINITY or cap < hard:
                    new_hard = hard if hard != resource.RLIM_INFINITY else cap
                    new_soft = (
                        cap
                        if soft == resource.RLIM_INFINITY
                        else min(soft, cap)
                    )
                    resource.setrlimit(res, (new_soft, min(new_hard, cap)))
                elif soft == resource.RLIM_INFINITY or cap < soft:
                    resource.setrlimit(res, (min(cap, hard), hard))
            except (OSError, ValueError):
                pass

    return _apply


def _minimal_env() -> Dict[str, str]:
    env: Dict[str, str] = {
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONIOENCODING": "utf-8",
    }
    for key in ("PATH", "LANG", "LC_ALL", "LC_CTYPE", "SYSTEMROOT"):
        val = os.environ.get(key)
        if val:
            env[key] = val
    return env


def _kill_process_group(proc: subprocess.Popen[bytes]) -> None:
    if os.name == "posix":
        try:
            os.killpg(proc.pid, signal.SIGKILL)
            return
        except OSError:
            pass
    try:
        proc.kill()
    except OSError:
        pass


# ══════════════════════════════════════════════════════════════
#  SANDBOX DRIVER
# ══════════════════════════════════════════════════════════════
def run_sandbox(
    filepath: str,
    function: str,
    tests: Sequence[Test],
    timeout: int = DEFAULT_TIMEOUT,
    strict_imports: bool = False,
) -> Dict[str, Any]:
    """Run `tests` against `filepath` in an isolated subprocess; return the
    graded payload (expected values never enter the subprocess)."""
    workdir = tempfile.mkdtemp(prefix="examshell-")
    runner = os.path.join(workdir, "runner.py")
    try:
        with open(runner, "w", encoding="utf-8") as fh:
            fh.write(RUNNER_SRC)
        inputs_bytes = json.dumps(
            [encode_value(list(args)) for args, _ in tests]
        ).encode("utf-8")

        # the runner stops grading after `deadline`; the subprocess timeout is
        # only the backstop for a runner that cannot be interrupted at all.
        deadline = timeout * (MAX_TIMEOUTS + 2) + 10
        cmd = [
            sys.executable,
            "-I",
            "-S",
            runner,
            os.path.abspath(filepath),
            function,
            str(timeout),
            str(MAX_TIMEOUTS),
            str(deadline),
            "1" if strict_imports else "0",
        ]
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=workdir,
            env=_minimal_env(),
            start_new_session=(os.name == "posix"),
            preexec_fn=_sandbox_preexec(deadline + 10),
        )
        try:
            stdout_bytes, _stderr_bytes = proc.communicate(
                input=inputs_bytes, timeout=deadline + 10
            )
        except subprocess.TimeoutExpired:
            _kill_process_group(proc)
            try:
                proc.communicate(timeout=2)
            except (subprocess.TimeoutExpired, OSError):
                pass
            return {
                "fatal": "GLOBAL_TIMEOUT",
                "detail": "no result after %ds" % (deadline + 10),
            }

        if proc.returncode != 0 or not stdout_bytes:
            return {
                "fatal": "NO_RESULT",
                "detail": "the sandbox died unexpectedly",
            }
        try:
            raw = json.loads(stdout_bytes.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            return {"fatal": "BAD_RESULT", "detail": str(exc)[:200]}
        if not isinstance(raw, dict):
            return {"fatal": "BAD_RESULT", "detail": "not a JSON object"}
        if "fatal" in raw:
            fatal = raw.get("fatal")
            detail = raw.get("detail", "")
            if not isinstance(fatal, str) or not isinstance(detail, str):
                return {"fatal": "BAD_RESULT", "detail": "invalid fatal shape"}
            return {"fatal": fatal, "detail": detail}

        outcomes = raw.get("outcomes")
        printed = raw.get("printed", 0)
        mutated = raw.get("mutated", False)
        if (
            not isinstance(outcomes, list)
            or type(printed) is not int
            or type(mutated) is not bool
        ):
            return {"fatal": "BAD_RESULT", "detail": "invalid payload fields"}
        if len(outcomes) != len(tests):
            return {
                "fatal": "BAD_RESULT",
                "detail": "expected %d results, got %d"
                % (len(tests), len(outcomes)),
            }

        results: List[Dict[str, Any]] = []
        for (_args, expected), entry in zip(tests, outcomes):
            if not isinstance(entry, dict):
                return {"fatal": "BAD_RESULT", "detail": "bad outcome entry"}
            if "err" in entry:
                err = entry["err"]
                if not isinstance(err, str):
                    return {"fatal": "BAD_RESULT", "detail": "bad error entry"}
                results.append({"ok": False, "got": err})
                continue
            val = entry.get("val")
            shown = entry.get("repr")
            if not isinstance(shown, str):
                return {"fatal": "BAD_RESULT", "detail": "missing repr"}
            if isinstance(val, dict) and val.get("__examshell__") == "raw":
                raw_repr = val.get("repr")
                results.append(
                    {
                        "ok": False,
                        "got": raw_repr
                        if isinstance(raw_repr, str)
                        else shown,
                    }
                )
                continue
            try:
                got = decode_value(val)
            except (KeyError, TypeError, ValueError):
                return {
                    "fatal": "BAD_RESULT",
                    "detail": "corrupt return value",
                }
            ok = deep_eq(got, expected)
            if (
                not ok
                and got is None
                and isinstance(entry.get("printed"), str)
            ):
                results.append(
                    {
                        "ok": False,
                        "got": "None  (printed %s instead)" % entry["printed"],
                    }
                )
                continue
            results.append({"ok": ok, "got": shown})

        return {"results": results, "printed": printed, "mutated": mutated}
    finally:
        _rmtree(workdir)


def _rmtree(path: str) -> None:
    shutil.rmtree(path, ignore_errors=True)


# ══════════════════════════════════════════════════════════════
#  GRADE
# ══════════════════════════════════════════════════════════════
def grade(
    ex_name: str,
    ex: Exercise,
    rendu_dir: str,
    rng: Optional[random.Random] = None,
    timeout: int = DEFAULT_TIMEOUT,
    fuzz: int = DEFAULT_FUZZ,
    strict_imports: bool = False,
    filepath: Optional[str] = None,
    tests: Optional[List[Test]] = None,
    plan: Optional[List[Tuple[str, List[Test]]]] = None,
) -> Report:
    """Grade one exercise and return a Report.

    Pass `plan` (from build_plan()) when you already built it, so the count
    you announced is the count you actually run; `tests` is the same thing
    for the single-function case. Otherwise a plan is built from `rng`.

    Unlike a plain `import` (only forbidden under --strict-imports, since
    it's usually still an honest attempt), a call listed in an exercise's
    own `forbidden` — e.g. `sorted`/`sort` on py_cryptic_sorter — trivialises
    exactly the thing the exercise is testing, so it always fails grading,
    no flag needed.
    """
    report = Report(ex_name, ex["function"])
    path = filepath or layout.exercise_path(rendu_dir, ex_name, ".py")
    started = time.time()

    if not os.path.isfile(path):
        return report.fail(
            "FILE_MISSING", layout.missing_detail(rendu_dir, ex_name, ".py")
        )

    imports = find_imports(path)
    if imports:
        listed = ", ".join(text for _, text in imports[:3])
        if strict_imports:
            return report.fail("FORBIDDEN", listed)
        report.warnings.append(
            "import found — forbidden in the real exam: %s" % listed
        )

    forbidden = find_forbidden_calls(path, ex.get("forbidden", ()))
    if forbidden:
        return report.fail("FORBIDDEN_CALL", ", ".join(forbidden))

    if plan is None:
        plan = (
            [(ex["function"], tests)]
            if tests is not None
            else build_plan(ex_name, ex, rng, fuzz)
        )

    multi = len(plan) > 1
    mutated, printed = False, 0
    for function, part_tests in plan:
        payload = run_sandbox(
            path, function, part_tests, timeout, strict_imports=strict_imports
        )
        if "fatal" in payload:
            report.duration = time.time() - started
            detail = str(payload.get("detail", ""))
            # With two functions to find, "Required function not found"
            # alone doesn't say which one is missing.
            if multi and detail:
                detail = "%s  (while grading %s)" % (detail, function)
            return report.fail(str(payload["fatal"]), detail)

        results = payload.get("results")
        if not isinstance(results, list) or len(results) != len(part_tests):
            report.duration = time.time() - started
            got_len = len(results) if isinstance(results, list) else -1
            return report.fail(
                "BAD_RESULT",
                "expected %d results, got %d" % (len(part_tests), got_len),
            )

        report.total += len(part_tests)
        for (args, expected), outcome in zip(part_tests, results):
            if not isinstance(outcome, dict):
                report.duration = time.time() - started
                return report.fail("BAD_RESULT", "malformed result entry")
            if outcome.get("ok") is True:
                report.passed += 1
            else:
                report.failures.append(
                    Failure(
                        args,
                        expected,
                        outcome.get("got", "?"),
                        function if multi else None,
                    )
                )
        mutated = mutated or bool(payload.get("mutated"))
        part_printed = payload.get("printed", 0)
        if type(part_printed) is int:
            printed += part_printed

    report.duration = time.time() - started
    if mutated:
        report.warnings.append(
            "your function modified its input arguments — "
            "return a NEW value instead"
        )
    if printed:
        report.warnings.append(
            "your function printed %d character(s) while being graded — "
            "the exam grades what you RETURN" % printed
        )
    return report


# ══════════════════════════════════════════════════════════════
#  BANK SELF-TEST  (make check)
# ══════════════════════════════════════════════════════════════
def oracle_source(ex: Exercise) -> str:
    """Every one of the exercise's oracles, each renamed to the function
    the student must write — a standalone module that is, by definition,
    a perfect submission. One `def` for the usual single-function
    exercise, one per part for a multi-function one (see parts_of()).

    Starts with a __future__ import so the oracles' annotations (written
    for this package's own type checking) are never evaluated in the
    sandbox — `list[int]` would be a TypeError there on Python 3.8."""
    chunks = ["from __future__ import annotations"]
    for part in parts_of(ex):
        src = inspect.getsource(part["oracle"])
        chunks.append(
            src.replace(
                "def " + part["oracle"].__name__, "def " + part["function"], 1
            )
        )
    return "\n\n".join(chunks)


def oracle_free_globals(ex: Exercise) -> List[str]:
    """Module-level names an oracle depends on — it must depend on none, or
    it cannot be extracted into a standalone file for the self-test."""
    names: Set[str] = set()
    for part in parts_of(ex):
        names.update(_free_globals(part["oracle"]))
    return sorted(names)


def selftest(
    exercises: Mapping[str, Exercise],
    groups: Mapping[Any, Sequence[str]],
    rng: random.Random,
    timeout: int = DEFAULT_TIMEOUT,
    fuzz: int = DEFAULT_FUZZ,
    log: Callable[[str], None] = print,
) -> int:
    """Validate a whole bank (exercises grouped by level or difficulty).

    `groups` maps each group key (a level number, a difficulty name, …) to
    the list of exercise names in it — bank modules build and validate this
    at import time, so an out-of-range or empty group already raised there;
    this only re-checks it defensively. Returns the number of problems found.
    """
    problems = 0

    def bad(msg: str) -> None:
        nonlocal problems
        problems += 1
        log("  FAIL  " + msg)

    for group, pool in groups.items():
        if not pool:
            bad("group %r has no exercise" % (group,))

    workdir = tempfile.mkdtemp(prefix="examshell-check-")
    try:
        for name in sorted(exercises):
            ex = exercises[name]

            free = oracle_free_globals(ex)
            if free:
                bad(
                    "%s: oracle is not self-contained, it needs %s"
                    % (name, ", ".join(free))
                )
            for part in parts_of(ex):
                if ("def %s(" % part["function"]) not in ex["subject"]:
                    bad(
                        "%s: subject does not show `def %s(`"
                        % (name, part["function"])
                    )
            if name not in ex["subject"]:
                bad("%s: subject does not mention the assignment name" % name)

            try:
                plan = build_plan(name, ex, rng, fuzz)
            except BankError as exc:
                bad(str(exc))
                continue

            # One standalone module holding every oracle this exercise
            # needs — a submission that must, by construction, score 100%.
            path = os.path.join(workdir, name + ".py")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(oracle_source(ex))

            broken = False
            for part, (function, tests) in zip(parts_of(ex), plan):
                if len(tests) < len(part["cases"]):
                    bad(
                        "%s: duplicate curated cases for %s" % (name, function)
                    )

                # every expected value must survive the trip to the sandbox
                for args, expected in tests:
                    if not json_stable(expected):
                        bad(
                            "%s: expected value %r does not survive the "
                            "sandbox round-trip" % (name, expected)
                        )
                        break

                # the oracle must be deterministic
                for args, expected in tests[: len(part["cases"])]:
                    if not deep_eq(
                        part["oracle"](*copy.deepcopy(args)), expected
                    ):
                        bad(
                            "%s: oracle is not deterministic on %r"
                            % (name, args)
                        )
                        break

                # …and it must score 100% through the real sandbox
                payload = run_sandbox(path, function, tests, timeout)
                if "fatal" in payload:
                    bad(
                        "%s: sandbox says %s (%s)"
                        % (name, payload["fatal"], payload.get("detail", ""))
                    )
                    broken = True
                    break
                failed = [
                    i for i, r in enumerate(payload["results"]) if not r["ok"]
                ]
                if failed:
                    bad(
                        "%s: oracle fails its own tests, e.g. %s%r"
                        % (name, function, tuple(tests[failed[0]][0]))
                    )
                    broken = True
                    break
                if payload.get("mutated"):
                    bad("%s: oracle mutates its input arguments" % name)
            if broken:
                continue
            log("  ok    %-32s %3d tests" % (name, plan_size(plan)))
    finally:
        _rmtree(workdir)
    return problems
