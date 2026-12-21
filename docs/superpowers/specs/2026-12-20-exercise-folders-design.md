# Exercise folders and submission reminders — design

Status: approved approach, design for review · 2026-12-20

## Why

In the real exam every exercise lives in its own folder,
`rendu/<exercise>/<exercise>.py` (C: `.c`), and the student pushes the
whole folder. Students lose exercises they actually solved by putting the
file in the wrong place, forgetting to push, or grading a file their
editor never saved. ExamShell today teaches the opposite habit: every
path is flat (`rendu/<exercise>.py`). The fix is to make the app use the
real layout everywhere and remind students of the three mistakes at the
moments they happen.

## Goals

- Python (Ranks 03/04/05) and C (Rank 02), exam and practice alike, use
  `<rendu>/<exercise>/<exercise><ext>`. Exercise names stay exactly as the
  banks have them (`py_cryptic_sorter/py_cryptic_sorter.py`), which is
  what the real exam expects.
- A file at the old flat path is **not** graded in the exam: it fails like
  the real moulinette with `expected rendu/<ex>/<ex>.py`.
- A short checklist (right folder · push the whole folder · save / turn on
  auto-save) at exam start and whenever a grade fails because the file is
  missing or misplaced.
- Existing students' flat files are moved once, automatically, with a
  message.

## Non-goals

- Simulating `git push`. The app grades what is on disk; the push
  reminder is text only.
- Renaming exercises or changing the subject header (`Expected files`
  stays `<exercise>.py`, as in the real subjects).

## Anti-goals

- Losing a student's code during the move or a sync. Every move is a
  rename that never overwrites; a conflict leaves both files and says so.
- Reminders on every `grademe` — they would stop being read.
- Any comfort in the exam beyond the checklist (AGENTS.md product rules).

## Approaches considered

1. **Remind only, keep the flat layout** — cheap, but keeps training the
   wrong habit. Rejected by the maintainer.
2. **Folders in the exam only, flat in practice** — two layouts to learn
   and two for sync to handle. Rejected.
3. **Folders everywhere + reminders + one-time migration** — chosen.

## The design

### One path function

`shell_common.solution_path()` becomes the single source of the path:
`os.path.join(cfg.rendu, ex_name, ex_name + sh.SOURCE_EXT)`. Every other
place that builds a path itself switches to it:
`examshell/examshell.py:402`, `examshell/grader.py:713`,
`c_exam/examshell.py:385`, `c_exam/grader.py:1453` and `:1668`,
`examshell/ui.py:537` and `:573`. Graders keep their `filepath`
parameter; callers pass the path.

### Stubs, `e`, headers

`write_stub` creates the exercise folder. C headers an exercise needs
(`list.h`, `ft_list.h`, `flood_fill.h`) are written into the exercise
folder, next to the `.c`, so `#include "list.h"` still works.

### Misplaced file

When the expected file is missing but `<rendu>/<ex><ext>` (the old flat
path) exists, the report is `FILE_MISSING` with the detail
`expected rendu/<ex>/<ex>.py — found rendu/<ex>.py: move it into its
folder`. Same rule in practice and exam; in the exam it is simply a
FAILURE like any other.

### Reminders

A three-line checklist:

```
Before you grade, like in the real exam:
  · your file is rendu/<exercise>/<exercise>.py — the folder counts
  · push the whole folder after every exercise
  · save the file (turn on auto-save in your editor)
```

Shown at exam start (TUI exam screen and line-based exam) and under a
`FILE_MISSING` result in every mode. Not shown elsewhere.

### Migration

At start-up, for each tester, every `<rendu>/<name><ext>` whose `<name>`
is a known exercise is moved to `<rendu>/<name>/<name><ext>` (plus its
C header, if the exercise has one and it sits next to it). If the target
already exists, the flat file stays and the student is told. A one-line
notice lists how many files moved. The `archive/` folder is left alone.
Idempotent: a second run finds nothing to move.

### Archive at the end of an exam

`archive_exam_solutions` moves whole exercise folders into
`<rendu>/archive/<stamp>/<exercise>/`.

### Sync

Sync looks one level down: the unit is `<exercise>/<file>` (`.py`, `.c`,
`.h`). It still skips `archive/` and dot-folders. Manifest keys become
`<slot>/<exercise>/<file>`. The traversal guard changes from "basename
only" to "exactly two parts, neither `.`/`..`/hidden, no separators".
Remote entries in the old flat form are migrated by the same rule as
local ones on the first sync after the update, so two devices on
different versions converge. A device still on an older version keeps
syncing flat files and ignores the folders; the new version moves those
flat files (or reports a conflict), so the docs tell students to update
every device. `docs/sync.md` and `docs/sync.de.md` get
the new layout.

### Docs

README (`you write in rendu/…`), `docs/python.md`, `docs/c.md`,
`docs/features.md`, the line-based UI's "Create file:" line, CHANGELOG.

## Constraints

Python 3.8 compatible, 79 columns, `mypy --strict`; tests patch every
data path (AGENTS.md). No new dependencies.

## Tests (regression)

- path function, stub creation (Python + C with header), grading from
  the folder;
- old flat file → `FILE_MISSING` with the move message, exam and practice;
- migration: moves, conflict leaves both, idempotent, ignores `archive/`
  and unknown names;
- archive moves folders;
- sync: nested files round-trip, flat remote entries migrate, `..` and
  hidden names are refused, `archive/` skipped;
- checklist appears at exam start and under FILE_MISSING only.

## Left to the builder

Exact wording of notices; where the start-up migration hooks in (once
per tester start, before the menu); helper names.
