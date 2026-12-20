"""Where a solution lives: ``<rendu>/<exercise>/<exercise><ext>``.

Every path rule is here so the testers, graders and UIs never join
paths themselves."""

from __future__ import annotations

import os
from typing import List, Tuple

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
