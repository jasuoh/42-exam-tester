#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
settings.py  ·  persistent CLI preferences, shared by both testers

A tiny JSON file at ~/.examshell/config.json holds a handful of "sticky"
preferences (timeout, fuzz, show-fails, C compiler, the exam picked last)
so students don't have to retype the same flags every run. Precedence is
always

    explicit CLI flag  >  saved config file  >  built-in default

File I/O here is best-effort on purpose: a locked-down exam machine may
have a read-only or missing $HOME, and a convenience feature must never
be the reason grading breaks. Every read/write swallows OSError.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from typing import Any, Dict, Mapping

# EXAMSHELL_HOME moves everything (stats, saved exams, reports, config) —
# e.g. into a folder iCloud/Dropbox already syncs, the zero-setup
# alternative to sync (examshell/sync.py).
DATA_DIR = os.environ.get("EXAMSHELL_HOME") or os.path.join(
    os.path.expanduser("~"), ".examshell"
)
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")

_SAFE_CC_RE = re.compile(
    r"^(?:[A-Za-z0-9_.-]+-)?(?:cc|gcc|clang|tcc|c89|c99|c11)"
    r"(?:-[0-9]+(?:\.[0-9]+)*)?(?:\.exe)?$"
)


def is_safe_cc(value: object) -> bool:
    """True when `value` looks like a C compiler name or path rather than
    an arbitrary command/script."""
    if not isinstance(value, str):
        return False
    text = value.strip()
    if not text or text != value or text.startswith("-") or "\x00" in text:
        return False
    if any(ch.isspace() for ch in text):
        return False
    return _SAFE_CC_RE.match(os.path.basename(text)) is not None


def write_atomic(path: str, text: str) -> None:
    """Write `text` to `path` via a unique temp file and os.replace: a run
    killed mid-write (ctrl+c, a closed laptop) leaves the old file, never a
    cut-off one that the next start reads as empty. Raises OSError like
    open()."""
    parent = os.path.dirname(os.path.abspath(path)) or "."
    tmp_path = ""
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=parent,
            prefix=".tmp-",
            delete=False,
        ) as fh:
            tmp_path = fh.name
            fh.write(text)
        os.replace(tmp_path, path)
    except BaseException:
        if tmp_path:
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise


# Keys this module will persist. Kept deliberately small: boolean flags
# like --no-color/--no-rich are left out because a plain store_true has
# no way to represent "explicitly turn back on" from the CLI, which would
# make a saved "off" sticky forever — everything below is instead a
# value flag (or has an unambiguous None-means-unset CLI default).
PERSISTABLE_KEYS = (
    "timeout",
    "fuzz",
    "show_fails",
    "cc",
    "auto_sync",
    "time_limit",
    # the language the app shows subjects in (examshell/subject_lang.py)
    "subject_lang",
    # the exam picked last (remember_exam()), so the next `make` opens on
    # it: the Python rank ("03"), and which tester the app was on ("py" or
    # "c")
    "rank",
    "tester",
    # guides opened / offers declined, per exercise (examshell/guides.py)
    "guides_seen",
    "guides_declined",
)


def load_config() -> Dict[str, Any]:
    """Return the saved preferences dict, or {} if none / unreadable."""
    try:
        with open(CONFIG_PATH, encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_config(values: Mapping[str, Any]) -> bool:
    """Persist `values` (only PERSISTABLE_KEYS, non-None). Best-effort."""
    data = {
        k: v
        for k, v in values.items()
        if k in PERSISTABLE_KEYS
        and v is not None
        and (k != "cc" or is_safe_cc(v))
    }
    try:
        os.makedirs(DATA_DIR, mode=0o700, exist_ok=True)
        write_atomic(
            CONFIG_PATH, json.dumps(data, indent=2, sort_keys=True) + "\n"
        )
        return True
    except OSError:
        return False


def update_config(key: str, value: Any) -> bool:
    """Change ONE saved preference, keeping every other one (save_config()
    replaces the whole file). Best-effort, like the rest."""
    data = load_config()
    data[key] = value
    return save_config(data)


def remember_exam(choice: str) -> bool:
    """Remember the exam the student switched to — "py03", "py04", ... or
    "c", the full-screen app's choice ids. Switching to C keeps the
    Python rank, so the line-based Python menu still opens on it."""
    data = load_config()
    if choice == "c":
        data["tester"] = "c"
    else:
        data["tester"] = "py"
        data["rank"] = choice[2:]
    return save_config(data)


def _valid_saved(key: str, value: Any, default: Any) -> bool:
    if key == "cc":
        return is_safe_cc(value)
    if key == "time_limit":
        return type(value) is int and value >= 1
    if key in ("timeout",):
        return type(value) is int and value >= 1
    if key in ("fuzz", "show_fails"):
        return type(value) is int and value >= 0
    if key == "auto_sync":
        return type(value) is bool
    if default is None:
        return True
    if type(default) is bool:
        return type(value) is bool
    if type(default) is int:
        return type(value) is int
    if isinstance(default, str):
        return isinstance(value, str)
    return True


def merged(
    args: object, config: Mapping[str, Any], key: str, default: Any
) -> Any:
    """CLI flag (if the user actually passed it) > config file > default."""
    value = getattr(args, key, None)
    if value is not None:
        return value
    if key not in config:
        return default
    saved = config[key]
    return saved if _valid_saved(key, saved, default) else default
