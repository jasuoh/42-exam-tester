# -*- coding: utf-8 -*-
"""
guides.py  ·  loader for the Markdown Learn guides and concept pages

A guide (examshell/guides/<exercise>.md) is a few steps — a question,
then a body revealed on space, an optional ``predict:`` — and a closing
``## hints`` block with the two-rung ladder.  Concept pages live in
guides/concepts/<name>.md: ``# Title``, then Markdown.  Pure parsing,
no UI and no rich: questions and bodies stay raw Markdown lines, the
app renders them.  The format:

    concepts: tuple-comparison, sorting-by-hand

    ## What does it really ask?
    ? question line(s), shown first
    body lines, Markdown
    ```python
    code: kept verbatim, never a directive (see: x here is code)
    ```                       (~~~ fences work the same way)
    predict: (3, "b") < (3, "a") = False
    see: sorting-by-hand

    ## hints
    [default]
    1: where it fails
    2: which idea it touches
"""
from __future__ import annotations

import os
import re
from typing import Dict, FrozenSet, List, NamedTuple, Optional, Tuple

from . import exam_bank, exam_bank_r04, settings

GUIDES_DIR = os.path.join(os.path.dirname(__file__), "guides")
CONCEPTS_DIR = os.path.join(GUIDES_DIR, "concepts")

# The exercises the Rank 03 and Rank 04 exams can draw: the ones a guide
# is written for.  Extra exercises and Rank 05 have none (yet).
IN_SCOPE: FrozenSet[str] = frozenset(
    name
    for bank in (exam_bank.EXERCISES, exam_bank_r04.EXERCISES)
    for name, ex in bank.items()
    if ex.get("standard")
)

_DIRECTIVE = re.compile(r"^[a-z_]+:")
# A Markdown code fence: ``` or ~~~ and an optional language, at most
# three spaces in.  It closes on a bare fence of the same character, at
# least as long — what rich's Markdown reads as a fence, too.
_FENCE = re.compile(r"^ {0,3}(`{3,}(?=[^`]*$)|~{3,})(.*)$")
_RUNG = re.compile(r"^(\d+):\s*(.*)$")


class GuideError(ValueError):
    """A malformed guide; the message names the file and the line."""


class Step(NamedTuple):
    title: str
    question: List[str]
    body: List[str]
    predict: Optional[Tuple[str, str]]
    see: List[str]


class Guide(NamedTuple):
    exercise: str
    concepts: List[str]
    steps: List[Step]
    hints: Dict[str, List[str]]  # label -> rungs in order


class Concept(NamedTuple):
    name: str
    title: str
    body: List[str]


class _StepDraft:
    """A step being read: question first, then body."""

    def __init__(self, title: str) -> None:
        self.title = title
        self.question: List[str] = []
        self.body: List[str] = []
        self.predict: Optional[Tuple[str, str]] = None
        self.see: List[str] = []

    def done(self) -> Step:
        body = list(self.body)
        while body and not body[-1].strip():
            body.pop()
        return Step(self.title, self.question, body, self.predict,
                    self.see)


class _Fences:
    """Tracks the code fences of a file, line by line."""

    def __init__(self) -> None:
        self.ticks = ""  # the open fence's ``` or ~~~; "" outside
        self.opened = 0  # its line number

    def code(self, no: int, line: str) -> bool:
        """Is `line` (number `no`) part of a fenced block, fences
        included?"""
        m = _FENCE.match(line)
        if self.ticks:
            if (m is not None and not m.group(2).strip()
                    and m.group(1)[0] == self.ticks[0]
                    and len(m.group(1)) >= len(self.ticks)):
                self.ticks = ""
            return True
        if m is not None:
            self.ticks, self.opened = m.group(1), no
            return True
        return False


def parse_guide(exercise: str, text: str) -> Guide:
    """Parse a guide; raise GuideError naming ``<exercise>.md:line``."""
    name = exercise + ".md"

    def fail(no: int, msg: str) -> GuideError:
        return GuideError("%s:%d: %s" % (name, no, msg))

    concepts: List[str] = []
    steps: List[Step] = []
    hints: Dict[str, List[str]] = {}
    cur: Optional[_StepDraft] = None
    cur_no = 0
    in_hints = False
    label: Optional[str] = None
    seen_content = False
    fences = _Fences()

    def close(no: int) -> None:
        if cur is not None:
            if not cur.question:
                raise fail(cur_no, "step %r has no '? ' question line"
                           % cur.title)
            steps.append(cur.done())

    for no, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if cur is not None and not in_hints and fences.code(no, line):
            cur.body.append(line)  # code, verbatim
            continue
        if in_hints:
            if not line.strip():
                continue
            if line.startswith("## "):
                raise fail(no, "'## hints' must be the last section")
            if line.startswith("[") and line.endswith("]"):
                label = line[1:-1].strip()
                if not label or label in hints:
                    raise fail(no, "empty or repeated hint label")
                hints[label] = []
                continue
            m = _RUNG.match(line)
            if m is None:
                raise fail(no, "expected '[label]' or '1: text' in hints")
            if label is None:
                raise fail(no, "hint rung before any [label]")
            if int(m.group(1)) != len(hints[label]) + 1:
                raise fail(no, "hint rungs must count 1, 2, ... in order")
            hints[label].append(m.group(2))
            continue

        if line.startswith("## "):
            title = line[3:].strip()
            if title.casefold() == "hints":
                close(no)
                cur = None
                in_hints = True
                continue
            close(no)
            cur, cur_no = _StepDraft(title), no
            seen_content = True
            continue

        if cur is None:
            if not line.strip():
                continue
            if line.startswith("concepts:") and not seen_content:
                concepts = [c.strip() for c in line[9:].split(",")
                            if c.strip()]
                seen_content = True
                continue
            raise fail(no, "text outside a '## ' step")

        if line.startswith("? ") or line == "?":
            if cur.body or cur.predict or cur.see:
                raise fail(no, "'? ' question lines must come first")
            cur.question.append(line[2:])
        elif line.startswith("predict:"):
            expr, sep, ans = line[8:].strip().rpartition(" = ")
            if not sep or not expr.strip() or not ans.strip():
                raise fail(no, "predict needs '<expr> = <answer>'")
            if cur.predict is not None:
                raise fail(no, "only one predict per step")
            cur.predict = (expr.strip(), ans.strip())
        elif line.startswith("see:"):
            ref = line[4:].strip()
            if not ref:
                raise fail(no, "see: needs a concept name")
            cur.see.append(ref)
        elif _DIRECTIVE.match(line):
            raise fail(no, "unknown directive %r"
                       % line.split(":", 1)[0])
        elif line.strip() or cur.body:
            cur.body.append(line)  # prose; leading blanks are dropped

    if fences.ticks:
        raise fail(fences.opened, "code fence never closed")
    close(len(text.splitlines()))
    if not steps:
        raise GuideError("%s:1: no steps" % name)
    return Guide(exercise, concepts, steps, hints)


def parse_concept(name: str, text: str) -> Concept:
    """A concept page: ``# Title`` on line 1, then Markdown."""
    lines = text.splitlines()
    if not lines or not lines[0].startswith("# "):
        raise GuideError("%s.md:1: first line must be '# <Title>'" % name)
    fences = _Fences()
    for no, line in enumerate(lines[1:], 2):
        fences.code(no, line.rstrip())
    if fences.ticks:
        raise GuideError("%s.md:%d: code fence never closed"
                         % (name, fences.opened))
    body = lines[1:]
    while body and not body[0].strip():
        body.pop(0)
    while body and not body[-1].strip():
        body.pop()
    return Concept(name, lines[0][2:].strip(), [b.rstrip() for b in body])


def _read(path: str) -> Optional[str]:
    """The file's text, None when it is missing.  Anything else that
    goes wrong (not UTF-8, a folder, no permission) is a GuideError:
    the screens catch only that and fall back to plain practice."""
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError) as exc:
        raise GuideError("%s: unreadable (%s)"
                         % (os.path.basename(path), exc)) from exc


def _safe_slug(name: str) -> bool:
    return (
        bool(name)
        and not name.startswith(".")
        and "/" not in name
        and "\\" not in name
        and ".." not in name
        and "\x00" not in name
    )


def load_guide(exercise: str) -> Optional[Guide]:
    """The exercise's guide, or None when it has no file."""
    if not _safe_slug(exercise):
        return None
    text = _read(os.path.join(GUIDES_DIR, exercise + ".md"))
    return None if text is None else parse_guide(exercise, text)


def load_concept(name: str) -> Optional[Concept]:
    """A concept page, or None when it has no file."""
    if not _safe_slug(name):
        return None
    text = _read(os.path.join(CONCEPTS_DIR, name + ".md"))
    return None if text is None else parse_concept(name, text)


def has_guide(exercise: str) -> bool:
    """An in-scope exercise with a guide file.  Only checks the file is
    there: a broken one is caught where it is opened (open_guide())."""
    return (
        _safe_slug(exercise)
        and exercise in IN_SCOPE
        and os.path.isfile(os.path.join(GUIDES_DIR, exercise + ".md"))
    )


def seen_guides() -> List[str]:
    """The exercises whose guide was opened on this device; a declined
    offer is in `declined_guides` instead."""
    seen = settings.load_config().get("guides_seen")
    if not isinstance(seen, list):
        return []
    return [name for name in seen if isinstance(name, str)]


def seen_guide(exercise: str) -> bool:
    """Was the guide opened on this device?"""
    return exercise in seen_guides()


def declined_guides() -> List[str]:
    """The exercises whose first-open offer was answered no."""
    declined = settings.load_config().get("guides_declined")
    if not isinstance(declined, list):
        return []
    return [name for name in declined if isinstance(name, str)]


def offered(exercise: str) -> bool:
    """Was the guide offered already?  Opening it or saying no both
    count, so the offer is asked once."""
    return seen_guide(exercise) or exercise in declined_guides()


def mark_guide_declined(exercise: str) -> None:
    """Remember a no, so the offer is not repeated.  Best-effort."""
    declined = declined_guides()
    if exercise not in declined:
        settings.update_config("guides_declined", declined + [exercise])


def mark_guide_seen(exercise: str) -> None:
    """Remember the guide was opened: Progress says "guide read" and
    the offer is not asked again.  Best-effort, like every settings
    write: unwritable means asked again."""
    seen = seen_guides()
    if exercise not in seen:
        settings.update_config("guides_seen", seen + [exercise])


def predict_ok(expected: str, answer: str) -> bool:
    """Typed answers match loosely: trimmed, case-insensitive.  A
    quoted string ("hI" or 'hI') is the exception: its case is the
    point, so it matches exactly, in either quotes or none."""
    want, got = expected.strip(), answer.strip()
    if len(want) >= 2 and want[0] == want[-1] and want[0] in "\"'":
        inner = want[1:-1]
        return got in (inner, '"' + inner + '"', "'" + inner + "'")
    return want.casefold() == got.casefold()
