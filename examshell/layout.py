"""Where a solution lives: ``<rendu>/<exercise>/<exercise><ext>``.

Every path rule is here so the testers, graders and UIs never join
paths themselves."""

from __future__ import annotations

import filecmp
import os
import shutil
from typing import Iterable, List, Mapping, NamedTuple, Tuple

# Folders inside rendu/ that are not exercises.
SKIP_DIRS: Tuple[str, ...] = ("archive",)


def exercise_path(rendu: str, ex_name: str, ext: str) -> str:
    return os.path.join(rendu, ex_name, ex_name + ext)


def flat_path(rendu: str, ex_name: str, ext: str) -> str:
    """The old location, before solutions got their own folder."""
    return os.path.join(rendu, ex_name + ext)


def checklist(path: str) -> List[str]:
    return [
        "Before you grade, like in the real exam:",
        "  · your file is %s — the folder counts" % path,
        "  · push the whole folder after every exercise",
        "  · save the file (turn on auto-save in your editor)",
    ]


def missing_detail(rendu: str, ex_name: str, ext: str) -> str:
    path = exercise_path(rendu, ex_name, ext)
    first = "expected %s" % path
    flat = flat_path(rendu, ex_name, ext)
    if os.path.isfile(flat):
        first += " — found %s: move it into its folder" % flat
    return first + "\n\n" + "\n".join(checklist(path))


class Migration(NamedTuple):
    """Flat file names (``py_inter.py``) moved, and left in place because
    the exercise folder already held a file."""

    moved: List[str]
    conflicts: List[str]
    # header placements (flat header, "<ex>/<header>") and the flat
    # headers that were removed afterwards — for the sync state
    headers: List[Tuple[str, str]] = []
    dropped: List[str] = []


def migrate(
    rendu: str,
    names: Iterable[str],
    ext: str,
    headers: Mapping[str, str],
) -> Migration:
    """Move old flat solutions into their exercise folders, once.

    Never overwrites or deletes a student's file: a move happens only
    when the target is free, otherwise both files stay and the flat one
    is reported as a conflict. ``headers`` maps exercise name -> header
    file (C), which follows its ``.c`` into the folder."""
    moved: List[str] = []
    conflicts: List[str] = []
    migrated: List[str] = []
    for name in names:
        flat = flat_path(rendu, name, ext)
        if not os.path.isfile(flat):
            continue
        target = exercise_path(rendu, name, ext)
        if os.path.exists(target):
            conflicts.append(name + ext)
            continue
        try:
            os.makedirs(os.path.dirname(target), exist_ok=True)
            os.rename(flat, target)
        except OSError:
            conflicts.append(name + ext)
            continue
        moved.append(name + ext)
        migrated.append(name)
    placed: List[Tuple[str, str]] = []
    dropped: List[str] = []
    _move_headers(rendu, names, ext, headers, migrated, placed, dropped)
    return Migration(sorted(moved), sorted(conflicts), placed, dropped)


def _move_headers(
    rendu: str,
    names: Iterable[str],
    ext: str,
    headers: Mapping[str, str],
    migrated: List[str],
    placed: List[Tuple[str, str]],
    dropped: List[str],
) -> None:
    wanted = {headers[n] for n in migrated if n in headers}
    for header in sorted(wanted):
        flat = os.path.join(rendu, header)
        if not os.path.isfile(flat):
            continue
        all_placed = True
        for name in migrated:
            if headers.get(name) != header:
                continue
            target = os.path.join(rendu, name, header)
            if os.path.exists(target):
                all_placed = all_placed and filecmp.cmp(
                    flat, target, shallow=False
                )
                continue
            try:
                shutil.copy2(flat, target)
                placed.append((header, "%s/%s" % (name, header)))
            except OSError:
                all_placed = False
        still_flat = any(
            headers.get(n) == header
            and os.path.isfile(flat_path(rendu, n, ext))
            for n in names
        )
        if all_placed and not still_flat:
            try:
                os.remove(flat)
                dropped.append(header)
            except OSError:
                pass
