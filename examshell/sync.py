#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sync.py  ·  carry your progress and solutions between devices via git

Set up once per device (the app's Settings, or --sync-setup URL), then sync
before and after practising (`s` in the app, or --sync). The remote is the
student's OWN (private) repository — there is no server of ours involved,
and nothing leaves the machine except towards that repo.

What travels, and how two devices' versions are combined:

  stats.jsonl            union of every graded attempt, ordered by time
  saved_exam_<tool>.json the newer one wins (a finished exam leaves a
                         tombstone — see session_store.clear() — so it
                         doesn't come back from the other device)
  reports/*.md           union (old exam reports; none are written any more)
  rendu/, c_rendu/       per <exercise>/<file> (one folder deep; the
                         archive/, dot-folders and deeper files stay
                         local), the newer edit wins; the older version
                         is kept in <data dir>/sync-backup/ — code is
                         never thrown away. An exercise's file an older
                         ExamShell pushed flat (rendu/a.py) is moved
                         into its folder in the repo first.
  config.json            NOT synced — settings like the compiler are
                         per device

No `git merge` ever runs: sync() fetches the remote state, combines it with
the local one by the rules above, writes the result to both sides, commits
and pushes. So there are never git conflicts for the student to resolve.
A solution file's edit time can't live in git (a checkout resets it), so
the repo keeps a small manifest.json of them.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import socket
import subprocess
import time
from typing import (
    Any,
    Collection,
    Dict,
    List,
    Mapping,
    Optional,
    Sequence,
    Set,
    Tuple,
)

from . import layout
from .settings import write_atomic

REPO_DIRNAME = "sync-repo"
BACKUP_DIRNAME = "sync-backup"
BRANCH = "main"
MANIFEST = "manifest.json"
SOLUTION_STATE = ".examshell-sync.json"
SOLUTION_EXTS = (".py", ".c", ".h")
GIT_TIMEOUT = 180  # seconds per git call (a password prompt may be waiting)

REPO_README = """# ExamShell progress

Synced by [ExamShell](https://github.com/jasuoh/42-exam-tester). Don't edit
by hand — sync on each device instead (`s` in the app, or
`python3 -m examshell --sync`).

**Keep this repository PRIVATE.** It contains your exam solutions, and
sharing solutions can count as cheating at 42.

- `data/` — practice history, saved exams
- `solutions/` — your `rendu/` and `c_rendu/` files, one folder per
  exercise (`solutions/rendu/<exercise>/<exercise>.py`)

Update ExamShell on every device you sync: an older version only knows
the old flat files and won't see the exercise folders.
"""


class SyncError(Exception):
    """Sync can't proceed — the message says what to do about it."""


class SyncResult(object):
    """What one sync moved, for the one-line summary."""

    def __init__(self) -> None:
        self.pulled: Dict[str, int] = {
            "attempts": 0,
            "solutions": 0,
            "reports": 0,
            "exams": 0,
            "removals": 0,
        }
        self.pushed: Dict[str, int] = {
            "attempts": 0,
            "solutions": 0,
            "reports": 0,
            "exams": 0,
            "removals": 0,
        }
        self.backups: List[
            str
        ] = []  # local files replaced by a newer remote version
        # "<slot>/<file>" flat copies left in the repo because their
        # folder version exists there too
        self.conflicts: List[str] = []
        self.committed = False

    def summary(self) -> str:
        def part(counts: Dict[str, int]) -> str:
            bits = [
                "%d %s" % (n, what if n != 1 else what.rstrip("s"))
                for what, n in counts.items()
                if n
            ]
            return ", ".join(bits) or "nothing new"

        text = "↓ from the repo: %s  ·  ↑ to the repo: %s" % (
            part(self.pulled),
            part(self.pushed),
        )
        if self.conflicts:
            text += " · %d old flat %s left in the repo: %s — %s" % (
                len(self.conflicts),
                "copy" if len(self.conflicts) == 1 else "copies",
                ", ".join(self.conflicts),
                "update ExamShell on every device",
            )
        return text


# ══════════════════════════════════════════════════════════════
#  GIT
# ══════════════════════════════════════════════════════════════
def repo_dir(data_dir: str) -> str:
    return os.path.join(data_dir, REPO_DIRNAME)


def is_configured(data_dir: str) -> bool:
    return os.path.isdir(os.path.join(repo_dir(data_dir), ".git"))


_URL_CREDS_RE = re.compile(r"([A-Za-z][A-Za-z0-9+.-]*://)([^/@\s]+)@")
_UNSAFE_GIT_TRANSPORT_RE = re.compile(r"^(?:ext|fd)::", re.IGNORECASE)


def _redact_url(text: str) -> str:
    """Strip embedded `user:token@` credentials before showing a git URL."""
    return _URL_CREDS_RE.sub(r"\1***@", text)


def _validate_remote_url(url: str) -> str:
    """Reject empty strings, git option flags (`-…`), and unsafe git
    transports (`ext::`, `fd::`) before passing `url` to git."""
    cleaned = url.strip()
    if (
        not cleaned
        or cleaned.startswith("-")
        or "\x00" in cleaned
        or "\n" in cleaned
        or "\r" in cleaned
    ):
        raise SyncError("invalid sync repository URL")
    if _UNSAFE_GIT_TRANSPORT_RE.match(cleaned):
        raise SyncError("unsupported git transport in sync URL")
    return cleaned


def _is_safe_regular(root: str, path: str) -> bool:
    """True when `path` is a non-symlink regular file (or doesn't exist yet)
    whose parent directories up to `root` are not symlinks and stay inside
    `root`."""
    try:
        real_root = os.path.realpath(root)
    except OSError:
        return False
    if os.path.islink(path):
        return False
    if os.path.exists(path) and not os.path.isfile(path):
        return False
    cur = os.path.abspath(path)
    abs_root = os.path.abspath(root)
    while True:
        parent = os.path.dirname(cur)
        if parent == cur or parent == abs_root:
            break
        if os.path.islink(parent):
            return False
        cur = parent
    real_parent = os.path.realpath(os.path.dirname(path))
    return (
        real_parent == real_root
        or real_parent.startswith(real_root + os.sep)
    )


def _git(
    repo: str, *args: str, check: bool = True
) -> subprocess.CompletedProcess[str]:
    try:
        proc = subprocess.run(
            ["git", "-C", repo] + list(args),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
            timeout=GIT_TIMEOUT,
        )
    except FileNotFoundError:
        raise SyncError("git isn't installed")
    except subprocess.TimeoutExpired:
        raise SyncError("git %s timed out after %ds" % (args[0], GIT_TIMEOUT))
    if check and proc.returncode != 0:
        msg = _redact_url((proc.stderr or proc.stdout).strip()[-600:])
        raise SyncError("git %s failed: %s" % (args[0], msg))
    return proc


def remote_url(data_dir: str) -> Optional[str]:
    if not is_configured(data_dir):
        return None
    proc = _git(repo_dir(data_dir), "remote", "get-url", "origin", check=False)
    raw = proc.stdout.strip()
    return _redact_url(raw) if raw else None


def setup(
    url: str,
    data_dir: str,
    solution_dirs: Mapping[str, str],
    device: Optional[str] = None,
    exercise_files: Optional[Mapping[str, Collection[str]]] = None,
) -> SyncResult:
    """Connect this device to `url` (clone it, or re-point an existing
    setup), then run a first sync. Returns that sync's SyncResult."""
    safe_url = _validate_remote_url(url)
    repo = repo_dir(data_dir)
    if is_configured(data_dir):
        _git(repo, "remote", "set-url", "origin", "--", safe_url)
    else:
        if os.path.exists(repo) or os.path.islink(repo):
            raise SyncError(
                "%s exists but isn't a git repository — move it away first"
                % repo
            )
        os.makedirs(data_dir, mode=0o700, exist_ok=True)
        _git(data_dir, "clone", "-q", "--", safe_url, REPO_DIRNAME)
    return sync(data_dir, solution_dirs, device, exercise_files)


def sync(
    data_dir: str,
    solution_dirs: Mapping[str, str],
    device: Optional[str] = None,
    exercise_files: Optional[Mapping[str, Collection[str]]] = None,
) -> SyncResult:
    """Pull, combine, push. `solution_dirs` maps a slot name ("rendu",
    "c_rendu") to that local directory; `exercise_files` maps a slot to
    its exercises' solution file names ("py_inter.py") — the flat files an
    older ExamShell may have pushed, which are moved into their folders
    (without it none are). Returns a SyncResult."""
    if not is_configured(data_dir):
        raise SyncError(
            "sync isn't set up on this device — add your private repo in "
            "the app's Settings (o) first (or run --sync-setup URL)"
        )
    repo = repo_dir(data_dir)
    device = device or socket.gethostname() or "a device"

    _git(repo, "fetch", "-q", "origin")
    if (
        _git(
            repo,
            "rev-parse",
            "--verify",
            "-q",
            "origin/" + BRANCH,
            check=False,
        ).returncode
        == 0
    ):
        # Our working copy is only ever written by sync() itself and every
        # local fact is re-read from data_dir below, so the remote state is
        # always the right base — no merge needed.
        _git(repo, "checkout", "-q", "-B", BRANCH, "origin/" + BRANCH)
        _git(repo, "reset", "-q", "--hard", "origin/" + BRANCH)
    else:
        _git(repo, "checkout", "-q", "-B", BRANCH)  # empty remote: first push

    result = SyncResult()
    data = os.path.join(repo, "data")
    if os.path.islink(data):
        raise SyncError("refusing to follow symlink at %s" % data)
    os.makedirs(data, exist_ok=True)
    _merge_stats(
        os.path.join(data_dir, "stats.jsonl"),
        os.path.join(data, "stats.jsonl"),
        result,
        local_root=data_dir,
        remote_root=repo,
    )
    _merge_saved_exams(data_dir, data, result, remote_root=repo)
    _merge_reports(
        os.path.join(data_dir, "reports"),
        os.path.join(data, "reports"),
        result,
        local_root=data_dir,
        remote_root=repo,
    )
    _merge_solutions(
        repo,
        solution_dirs,
        os.path.join(data_dir, BACKUP_DIRNAME),
        result,
        exercise_files or {},
    )
    readme = os.path.join(repo, "README.md")
    if os.path.islink(readme):
        os.unlink(readme)
    write_atomic(readme, REPO_README)

    _git(repo, "add", "-A")
    if _git(repo, "diff", "--cached", "--quiet", check=False).returncode != 0:
        identity: List[str] = []
        if not _git(repo, "config", "user.email", check=False).stdout.strip():
            identity = [
                "-c",
                "user.name=ExamShell sync",
                "-c",
                "user.email=examshell@localhost",
            ]
        # never ask for a GPG passphrase just to save practice progress
        _git(
            repo,
            *(
                identity
                + [
                    "-c",
                    "commit.gpgsign=false",
                    "commit",
                    "-q",
                    "-m",
                    "sync from %s" % device,
                ]
            ),
        )
        result.committed = True
    if (
        result.committed
        or _git(
            repo,
            "rev-parse",
            "--verify",
            "-q",
            "origin/" + BRANCH,
            check=False,
        ).returncode
        != 0
    ):
        if (
            _git(
                repo, "rev-parse", "--verify", "-q", "HEAD", check=False
            ).returncode
            == 0
        ):
            _git(repo, "push", "-q", "-u", "origin", BRANCH)
    return result


# ══════════════════════════════════════════════════════════════
#  MERGE RULES
# ══════════════════════════════════════════════════════════════
def _read_lines(path: str) -> List[str]:
    if os.path.islink(path):
        return []
    try:
        with open(path, encoding="utf-8") as fh:
            return [line.strip() for line in fh if line.strip()]
    except OSError:
        return []


def _canonical(line: str) -> Optional[Tuple[Any, str]]:
    """(ts, canonical json) for a stats line, or None when it's torn."""
    try:
        entry = json.loads(line)
    except ValueError:
        return None
    if not isinstance(entry, dict):
        return None
    return entry.get("ts", 0), json.dumps(entry, sort_keys=True)


def _merge_stats(
    local_path: str,
    remote_path: str,
    result: SyncResult,
    local_root: Optional[str] = None,
    remote_root: Optional[str] = None,
) -> None:
    l_root = local_root or os.path.dirname(local_path)
    r_root = remote_root or os.path.dirname(remote_path)
    if not _is_safe_regular(l_root, local_path) or not _is_safe_regular(
        r_root, remote_path
    ):
        return
    local = {c for c in map(_canonical, _read_lines(local_path)) if c}
    remote = {c for c in map(_canonical, _read_lines(remote_path)) if c}
    merged = sorted(local | remote)
    result.pulled["attempts"] += len(remote - local)
    result.pushed["attempts"] += len(local - remote)
    text = "".join(line + "\n" for _ts, line in merged)
    for path, side in ((local_path, local), (remote_path, remote)):
        if side != set(merged):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            # temp file + replace: an interrupted sync must not leave a
            # cut-off stats file — it holds the whole attempt history
            write_atomic(path, text)


def _exam_stamp(path: str) -> float:
    """When a saved-exam file was last written: its saved_at / cleared_at,
    or (a save from before sync existed) the file's own mtime."""
    if os.path.islink(path):
        return -1
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return -1
    if isinstance(data, dict):
        stamp = data.get("saved_at") or data.get("cleared_at")
        if isinstance(stamp, (int, float)) and stamp:
            return float(stamp)
    return os.path.getmtime(path)


def _merge_saved_exams(
    local_dir: str,
    remote_dir: str,
    result: SyncResult,
    remote_root: Optional[str] = None,
) -> None:
    if os.path.islink(local_dir) or os.path.islink(remote_dir):
        return
    r_root = remote_root or remote_dir
    names: Set[str] = set()
    for folder in (local_dir, remote_dir):
        if os.path.isdir(folder) and not os.path.islink(folder):
            names.update(
                n
                for n in os.listdir(folder)
                if n.startswith("saved_exam_") and n.endswith(".json")
            )
    for name in sorted(names):
        local, remote = (
            os.path.join(local_dir, name),
            os.path.join(remote_dir, name),
        )
        if not _is_safe_regular(local_dir, local) or not _is_safe_regular(
            r_root, remote
        ):
            continue
        l_stamp = _exam_stamp(local) if os.path.exists(local) else -1
        r_stamp = _exam_stamp(remote) if os.path.exists(remote) else -1
        if r_stamp > l_stamp:
            os.makedirs(local_dir, exist_ok=True)
            shutil.copyfile(remote, local)
            result.pulled["exams"] += 1
        elif l_stamp > r_stamp:
            shutil.copyfile(local, remote)
            result.pushed["exams"] += 1


def _merge_reports(
    local_dir: str,
    remote_dir: str,
    result: SyncResult,
    local_root: Optional[str] = None,
    remote_root: Optional[str] = None,
) -> None:
    if os.path.islink(local_dir) or os.path.islink(remote_dir):
        return
    l_root = local_root or local_dir
    r_root = remote_root or remote_dir

    def listing(folder: str, root: str) -> Set[str]:
        if not os.path.isdir(folder) or os.path.islink(folder):
            return set()
        out: Set[str] = set()
        for name in os.listdir(folder):
            if name.startswith(".") or not name.endswith(".md"):
                continue
            full = os.path.join(folder, name)
            if os.path.isfile(full) and _is_safe_regular(root, full):
                out.add(name)
        return out

    local = listing(local_dir, l_root)
    remote = listing(remote_dir, r_root)
    for name in sorted(remote - local):
        src = os.path.join(remote_dir, name)
        dst = os.path.join(local_dir, name)
        if not _is_safe_regular(r_root, src) or os.path.islink(dst):
            continue
        os.makedirs(local_dir, exist_ok=True)
        shutil.copyfile(src, dst)
        result.pulled["reports"] += 1
    for name in sorted(local - remote):
        src = os.path.join(local_dir, name)
        dst = os.path.join(remote_dir, name)
        if not _is_safe_regular(l_root, src) or os.path.islink(dst):
            continue
        os.makedirs(remote_dir, exist_ok=True)
        shutil.copyfile(src, dst)
        result.pushed["reports"] += 1


def _sha(path: str) -> str:
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def _safe_key(key: str) -> bool:
    """A solution as sync names it: ``<exercise>/<file>``, exactly one
    folder deep. Anything else — a path that climbs out (``..``), hides
    (``.git``), goes deeper, or is the exam archive — is never synced,
    whichever side it came from."""
    parts = key.split("/")
    if len(parts) != 2:
        return False
    for part in parts:
        if (
            not part
            or part.startswith(".")
            or "\\" in part
            or os.sep in part
            or (os.altsep is not None and os.altsep in part)
        ):
            return False
    return parts[0] not in layout.SKIP_DIRS and parts[1].endswith(
        SOLUTION_EXTS
    )


def _solution_files(folder: str) -> Set[str]:
    """The ``<exercise>/<file>`` keys of the solutions in `folder`."""
    if not os.path.isdir(folder):
        return set()
    keys: Set[str] = set()
    for ex in os.listdir(folder):
        sub = os.path.join(folder, ex)
        if not os.path.isdir(sub) or os.path.islink(sub):
            continue
        for name in os.listdir(sub):
            key = "%s/%s" % (ex, name)
            if _safe_key(key) and os.path.isfile(os.path.join(sub, name)):
                keys.add(key)
    return keys


def _key_path(folder: str, key: str) -> str:
    return os.path.join(folder, *key.split("/"))


def _timestamps(value: Any) -> Dict[str, float]:
    if not isinstance(value, dict):
        return {}
    return {
        key: float(stamp)
        for key, stamp in value.items()
        if isinstance(key, str)
        and type(stamp) in (int, float)
        and math.isfinite(stamp)
        and stamp >= 0
    }


def _solution_state(folder: str) -> Tuple[Set[str], Dict[str, float]]:
    try:
        with open(
            os.path.join(folder, SOLUTION_STATE), encoding="utf-8"
        ) as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return set(), {}
    if not isinstance(data, dict):
        return set(), {}
    seen = data.get("seen", [])
    return (
        {n for n in seen if isinstance(n, str)}
        if isinstance(seen, list)
        else set(),
        _timestamps(data.get("removed")),
    )


def _save_solution_state(
    folder: str, seen: Set[str], removed: Dict[str, float]
) -> None:
    os.makedirs(folder, exist_ok=True)
    write_atomic(
        os.path.join(folder, SOLUTION_STATE),
        json.dumps({"seen": sorted(seen), "removed": removed}) + "\n",
    )


def rename_seen(folder: str, renames: Mapping[str, str]) -> None:
    """Follow solutions that moved (``a.py`` -> ``a/a.py``): without
    this the next sync would read the old names as deletions. Also
    renames names whose file is already gone (archived or deleted
    before the move): sync ignores flat names, so their removal would
    never reach the repo. Of two removals of one file the newer wins."""
    if not os.path.isfile(os.path.join(folder, SOLUTION_STATE)):
        return
    seen, removed = _solution_state(folder)
    new_seen = {renames.get(n, n) for n in seen}
    new_removed: Dict[str, float] = {}
    for name, when in removed.items():
        key = renames.get(name, name)
        new_removed[key] = max(new_removed.get(key, 0), when)
    if new_seen != seen or new_removed != removed:
        _save_solution_state(folder, new_seen, new_removed)


def track_headers(
    folder: str, placed: Sequence[Tuple[str, str]], dropped: Sequence[str]
) -> None:
    """A header copied into exercise folders: record the new names the
    way the flat one was (seen / removed), and forget the flat name only
    if that file is gone."""
    if not os.path.isfile(os.path.join(folder, SOLUTION_STATE)):
        return
    seen, removed = _solution_state(folder)
    for flat, new in placed:
        if flat in seen:
            seen.add(new)
        if flat in removed:
            removed[new] = removed[flat]
    for flat in dropped:
        seen.discard(flat)
        removed.pop(flat, None)
    _save_solution_state(folder, seen, removed)


def mark_removed(folder: str, names: Sequence[str]) -> None:
    """Remember an archive even before this folder's first sync.
    `names` are ``<exercise>/<file>`` keys; others are kept but ignored.

    This stays beside the solutions, so changing --rendu cannot make a
    fresh folder look like deletions from the previously used one.
    """
    seen, removed = _solution_state(folder)
    now = time.time()
    for name in names:
        removed[name] = now
        seen.discard(name)
    _save_solution_state(folder, seen, removed)


def _backup_solution(
    path: str,
    root: str,
    stamp: str,
    slot: str,
    name: str,
    result: SyncResult,
) -> None:
    backup = os.path.join(root, stamp, slot, *name.split("/"))
    os.makedirs(os.path.dirname(backup), exist_ok=True)
    candidate, number = backup, 1
    while os.path.exists(candidate):
        candidate = "%s.%d" % (backup, number)
        number += 1
    shutil.copy2(path, candidate)
    result.backups.append(candidate)


def _unfold_flat_remote(
    remote_dir: str,
    slot: str,
    known: Collection[str],
    mtimes: Dict[str, float],
    deleted: Dict[str, float],
    result: SyncResult,
) -> None:
    """Move what an older ExamShell pushed flat (``<slot>/a.py``) into its
    folder (``<slot>/a/a.py``) in the repo copy, so it merges like every
    other solution. Only `known` file names (this slot's exercises) are
    moved; other flat files stay where they are, unsynced, like a flat
    file whose folder form is already there (reported as a conflict).
    Flat headers stay too (copied into the folder of a moved ``.c`` that
    includes them) — nothing in the repo is deleted."""
    names = (
        sorted(os.listdir(remote_dir)) if os.path.isdir(remote_dir) else []
    )

    def plain_file(name: str) -> bool:
        path = os.path.join(remote_dir, name)
        return os.path.isfile(path) and not os.path.islink(path)

    headers = {n for n in names if n.endswith(".h") and plain_file(n)}
    for name in names:
        stem, ext = os.path.splitext(name)
        new = "%s/%s" % (stem, name)
        if name not in known or not _safe_key(new):
            continue
        if not plain_file(name):
            continue
        folder = os.path.join(remote_dir, stem)
        target = os.path.join(folder, name)
        if os.path.lexists(target):
            result.conflicts.append(slot + "/" + name)
            continue
        if os.path.islink(folder):
            continue
        if os.path.lexists(folder) and not os.path.isdir(folder):
            continue
        os.makedirs(folder, exist_ok=True)
        os.rename(os.path.join(remote_dir, name), target)
        old_key, new_key = slot + "/" + name, slot + "/" + new
        if old_key in mtimes:
            mtimes[new_key] = mtimes.pop(old_key)
        if old_key in deleted:  # kept as well, for not-yet-updated devices
            deleted[new_key] = max(deleted.get(new_key, 0), deleted[old_key])
        if ext == ".c":
            with open(target, encoding="utf-8", errors="replace") as fh:
                code = fh.read()
            for header in sorted(headers):
                place = os.path.join(folder, header)
                if '"%s"' % header not in code or os.path.lexists(place):
                    continue
                shutil.copy2(os.path.join(remote_dir, header), place)
                if slot + "/" + header in mtimes:
                    mtimes["%s/%s/%s" % (slot, stem, header)] = mtimes[
                        slot + "/" + header
                    ]
    # a flat file archived on an older device: its removal follows the
    # file into the folder form, unless that form is in the repo already
    for key, when in sorted(deleted.items()):
        slot_part, _, name = key.partition("/")
        stem = os.path.splitext(name)[0]
        new = "%s/%s" % (stem, name)
        if (
            slot_part != slot
            or name not in known
            or not _safe_key(new)
            or os.path.lexists(_key_path(remote_dir, new))
        ):
            continue
        new_key = slot + "/" + new
        deleted[new_key] = max(deleted.get(new_key, 0), when)


def _merge_solutions(
    repo: str,
    solution_dirs: Mapping[str, str],
    backup_root: str,
    result: SyncResult,
    exercise_files: Mapping[str, Collection[str]],
) -> None:
    manifest_path = os.path.join(repo, MANIFEST)
    if os.path.islink(manifest_path):
        os.unlink(manifest_path)
    try:
        with open(manifest_path, encoding="utf-8") as fh:
            manifest = json.load(fh)
    except (OSError, ValueError):
        manifest = {}
    if not isinstance(manifest, dict):
        manifest = {}
    mtimes = _timestamps(manifest.get("solutions"))
    deleted = _timestamps(manifest.get("removed"))
    manifest["solutions"], manifest["removed"] = mtimes, deleted
    stamp = time.strftime("%Y%m%d_%H%M%S")

    for slot, local_dir in sorted(solution_dirs.items()):
        remote_dir = os.path.join(repo, "solutions", slot)
        if os.path.islink(os.path.join(repo, "solutions")) or os.path.islink(
            remote_dir
        ):
            continue  # a repo that points outside itself: not followed
        _unfold_flat_remote(
            remote_dir,
            slot,
            set(exercise_files.get(slot, ())),
            mtimes,
            deleted,
            result,
        )
        local_files = _solution_files(local_dir)
        seen, removed = _solution_state(local_dir)
        # an unsafe or old flat name in the state is ignored, never
        # turned into a removal
        for name in seen - local_files:
            if _safe_key(name):
                removed[name] = time.time()
        # Keep pending removals even if commit/push later fails.
        _save_solution_state(local_dir, local_files, removed)
        for name in sorted(
            local_files | _solution_files(remote_dir) | set(removed)
        ):
            if not _safe_key(name):
                continue
            key = "%s/%s" % (slot, name)
            local, remote = (
                _key_path(local_dir, name),
                _key_path(remote_dir, name),
            )
            if (
                os.path.islink(os.path.dirname(remote))
                or os.path.islink(remote)
                or os.path.islink(os.path.dirname(local))
                or os.path.islink(local)
            ):
                continue
            has_local, has_remote = (
                os.path.isfile(local),
                os.path.isfile(remote),
            )
            remote_mtime = mtimes.get(key, 0)

            deletion = max(removed.get(name, 0), deleted.get(key, 0))
            local_mtime = os.path.getmtime(local) if has_local else -1
            if deletion:
                if deletion > deleted.get(key, 0):
                    result.pushed["removals"] += 1
                deleted[key] = removed[name] = deletion
                if has_local and local_mtime <= deletion:
                    _backup_solution(
                        local, backup_root, stamp, slot, name, result
                    )
                    os.remove(local)
                    has_local = False
                    result.pulled["removals"] += 1
                if has_remote and remote_mtime <= deletion:
                    _backup_solution(
                        remote,
                        backup_root,
                        stamp,
                        "remote-" + slot,
                        name,
                        result,
                    )
                    os.remove(remote)
                    mtimes.pop(key, None)
                    has_remote = False
                if not has_local and not has_remote:
                    continue

            if has_local and has_remote and _sha(local) == _sha(remote):
                mtimes[key] = max(local_mtime, remote_mtime)
                continue
            if has_remote and (not has_local or remote_mtime > local_mtime):
                if has_local:  # keep the older version, never lose code
                    _backup_solution(
                        local, backup_root, stamp, slot, name, result
                    )
                os.makedirs(os.path.dirname(local), exist_ok=True)
                shutil.copyfile(remote, local)
                if remote_mtime:
                    os.utime(local, (remote_mtime, remote_mtime))
                result.pulled["solutions"] += 1
            else:
                os.makedirs(os.path.dirname(remote), exist_ok=True)
                shutil.copyfile(local, remote)
                mtimes[key] = local_mtime
                result.pushed["solutions"] += 1
        _save_solution_state(local_dir, _solution_files(local_dir), removed)

    write_atomic(
        manifest_path, json.dumps(manifest, indent=1, sort_keys=True) + "\n"
    )
