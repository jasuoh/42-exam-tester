# Exercise Folders and Submission Reminders Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every solution lives at `<rendu>/<exercise>/<exercise><ext>` (Python and C, exam and practice), old flat files are moved once, sync and the exam archive understand folders, and a three-line checklist reminds students of folder / push / save.

**Architecture:** A new pure module `examshell/layout.py` owns every path rule, the checklist text and the one-time migration; both testers, both graders, the UIs, the archive and sync call it instead of joining paths themselves. Sync's unit becomes `<exercise>/<file>`.

**Tech Stack:** Python 3.8+ stdlib, Textual (TUI only), `unittest`.

**Spec:** `docs/superpowers/specs/2026-12-20-exercise-folders-design.md`

## Global Constraints

- Python 3.8 compatible: `from __future__ import annotations` in every module; runtime aliases with `typing.List` / `Optional`.
- 79 columns, `make lint` clean (ruff, flake8, `mypy --strict`), typed tests.
- No new dependencies.
- Tests never touch the real `~/.examshell`: patch `stats.DATA_DIR`/`STATS_PATH`, `session_store.DATA_DIR`, `settings.DATA_DIR`/`CONFIG_PATH`; use temp `rendu` dirs.
- Never overwrite or delete a student's file: moves use `os.rename` only when the target does not exist; conflicts leave both files.
- Exercise names unchanged (`py_cryptic_sorter/py_cryptic_sorter.py`); subject header `Expected files` unchanged.
- Checklist wording (exact):
  ```
  Before you grade, like in the real exam:
    · your file is {path} — the folder counts
    · push the whole folder after every exercise
    · save the file (turn on auto-save in your editor)
  ```
- User-facing text English; CHANGELOG entry under 1.0.1; `docs/sync.de.md` in German.

## Review Focus

1. **Sync state after migration** — `.examshell-sync.json` lists `seen` names in the old flat form; after the move they must be renamed to `<ex>/<file>`, or sync records a *removal* and deletes the flat copy on the other device. Expect: migrating then syncing reports 0 removals. (Task 3 test `test_migration_renames_sync_state`.)
2. **A flat file and a folder file both exist** (student created a new one by hand) — migration must leave both and report a conflict; grading uses the folder file. (Task 3 test `test_conflict_leaves_both`.)
3. **`rendu/archive/` and unknown files** — migration, grade-all and sync must ignore `archive/`, dot-folders and files whose name is not an exercise. (Tasks 3 and 5.)
4. **C header next to the solution** — `list.h` must move with the `.c` and be created in the exercise folder, or `#include "list.h"` breaks. (Tasks 2 and 3.)
5. **Hostile remote paths in sync** — a remote `solutions/rendu/../x.py` or `.hidden/x.py` must be skipped. (Task 5 test `test_remote_traversal_is_skipped`.)

---

### Task 1: `layout` module and the Python path

**Files:**
- Create: `examshell/layout.py`
- Modify: `examshell/shell_common.py:247-248`, `examshell/examshell.py:395-402` (`write_stub`), `examshell/grader.py:713-719`, `examshell/ui.py:537` and `:573`
- Test: `tests/test_layout.py` (new); update flat paths in `tests/test_grader.py`, `tests/test_examshell.py`, `tests/test_ranks.py`, `tests/test_shell_common.py`, `tests/test_tui_app.py`, `tests/test_ui.py`, `tests/test_feedback_autosync.py`

**Interfaces:**
- Produces (`examshell/layout.py`):
  - `exercise_path(rendu: str, ex_name: str, ext: str) -> str` → `rendu/ex/ex.ext`
  - `flat_path(rendu: str, ex_name: str, ext: str) -> str` → `rendu/ex.ext`
  - `checklist(path: str) -> List[str]` → the 4 lines of the Global Constraints wording
  - `missing_detail(rendu: str, ex_name: str, ext: str) -> str` → `"expected <exercise_path>"`, plus `" — found <flat_path>: move it into its folder"` when the flat file exists, then a blank line and the checklist
  - `SKIP_DIRS: Tuple[str, ...] = ("archive",)`
- `shell_common.solution_path(sh, ex_name, cfg)` keeps its signature, returns `layout.exercise_path(cfg.rendu, ex_name, sh.SOURCE_EXT)`.

- [ ] **Step 1: Write failing tests** in `tests/test_layout.py`: `test_exercise_path` (`exercise_path("r", "py_inter", ".py") == os.path.join("r", "py_inter", "py_inter.py")`), `test_missing_detail_points_at_flat_file` (create `r/py_inter.py` in a temp dir; detail contains `"found"`, `"move it into its folder"` and `"push the whole folder"`), `test_missing_detail_without_flat_file` (no `"found"`); in `tests/test_grader.py` `test_flat_file_is_not_graded` (solution only at the flat path → `report.fatal == "FILE_MISSING"` and detail contains `"move it into its folder"`), `test_grades_from_the_exercise_folder`.
- [ ] **Step 2: Run** `.venv/bin/python -m unittest tests.test_layout tests.test_grader` — expect ImportError / failures.
- [ ] **Step 3: Implement** `examshell/layout.py`; switch `solution_path`, Python `grader.grade` default path (`filepath or layout.exercise_path(rendu_dir, ex_name, ".py")`, FILE_MISSING detail from `missing_detail`), `write_stub` (`os.makedirs(os.path.dirname(path), exist_ok=True)`), and both `ui.py` lines to `layout.exercise_path`.
- [ ] **Step 4: Update** every test that writes a flat solution to write it via `layout.exercise_path` (creating the folder). Run `make unit` — expect OK.
- [ ] **Step 5: Commit** `git commit -m "Python: solutions live in rendu/<exercise>/<exercise>.py"`

### Task 2: The C path and headers

**Files:**
- Modify: `c_exam/examshell.py:378-440` (`write_stub`), `c_exam/grader.py:1453-1458` and `:1668-1673`
- Test: `tests/test_c_examshell.py`, `tests/test_c_grader.py`

**Interfaces:**
- Consumes: `layout.exercise_path`, `layout.missing_detail` (ext `".c"`).
- The header (`grader.header_filename(ex)`) is written to `os.path.dirname(path)`, i.e. the exercise folder.

- [ ] **Step 1: Write failing tests:** `test_stub_goes_in_the_exercise_folder` (C function stub for `sort_list` → `c_rendu/sort_list/sort_list.c` and `c_rendu/sort_list/list.h` exist), `test_flat_c_file_is_not_graded` (FILE_MISSING with the move message), `test_grades_list_exercise_from_folder` (a correct `sort_list` with `#include "list.h"` in its folder passes).
- [ ] **Step 2: Run** `.venv/bin/python -m unittest tests.test_c_examshell tests.test_c_grader` — expect failures.
- [ ] **Step 3: Implement** the C `write_stub` and both `grader` default paths via `layout`.
- [ ] **Step 4: Update** C tests' flat paths; run `make c-test` — expect OK.
- [ ] **Step 5: Commit** `git commit -m "C: solutions live in c_rendu/<exercise>/<exercise>.c, headers beside them"`

### Task 3: One-time migration of flat files

**Files:**
- Modify: `examshell/layout.py`, `examshell/sync.py` (export a state-rename helper), `examshell/shell_common.py` (call site), `examshell/tui/app.py` (notify)
- Test: `tests/test_layout.py`

**Interfaces:**
- Produces:
  - `class Migration(NamedTuple): moved: List[str]; conflicts: List[str]` (entries are flat file names)
  - `layout.migrate(rendu: str, names: Iterable[str], ext: str, headers: Mapping[str, str]) -> Migration` — `headers` maps exercise name → header file name (C only, `{}` for Python). For each `name` with `rendu/name.ext`: if `rendu/name/name.ext` missing, `os.makedirs` + `os.rename`; also move `rendu/<header>` into the folder when no other exercise's flat file still needs it and the target is free (copy if still needed). Otherwise record a conflict. Ignores everything else.
  - `sync.rename_seen(folder: str, renames: Mapping[str, str]) -> None` — rewrites `.examshell-sync.json` `seen` and `removed` keys (`"py_inter.py"` → `"py_inter/py_inter.py"`); no-op when the file is absent.
  - `shell_common.migrate_layout(sh: Tester, cfg: TesterConfig) -> Optional[str]` — runs `migrate` for `sh.ALL_EXERCISES`, calls `rename_seen`, returns a one-line notice (`"moved N solutions into their exercise folders"` / `"… — K left in place: a file already exists in the folder"`) or None.
- Called once per start: in both testers' `main()` before the menu, and the TUI shows the notice with `notify` on mount.

- [ ] **Step 1: Write failing tests:** `test_moves_flat_files`, `test_conflict_leaves_both`, `test_second_run_moves_nothing`, `test_ignores_archive_and_unknown_names`, `test_c_header_moves_with_its_file`, `test_shared_header_is_copied_while_still_needed`, `test_migration_renames_sync_state` (state `seen: ["py_inter.py"]` → `["py_inter/py_inter.py"]`).
- [ ] **Step 2: Run** `.venv/bin/python -m unittest tests.test_layout` — expect failures.
- [ ] **Step 3: Implement** `Migration`, `migrate`, `rename_seen`, `migrate_layout` and the two call sites.
- [ ] **Step 4: Run** `make unit` — expect OK.
- [ ] **Step 5: Commit** `git commit -m "Move existing flat solutions into exercise folders once"`

### Task 4: Exam archive moves folders

**Files:**
- Modify: `examshell/shell_common.py:304-332` (`archive_exam_solutions`)
- Test: `tests/test_shell_common.py`

**Interfaces:**
- Archive layout: `<rendu>/archive/<stamp>/<exercise>/` (whole folder moved with `os.replace`). `sync.mark_removed(cfg.rendu, [...])` receives `"<exercise>/<file>"` keys for every file in each moved folder.

- [ ] **Step 1: Write failing test** `test_archive_moves_exercise_folders` (folder with `.py` → `archive/<stamp>/py_inter/py_inter.py` exists, `rendu/py_inter` gone, practice-only folders untouched).
- [ ] **Step 2: Run** — expect failure.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `make unit` — expect OK.
- [ ] **Step 5: Commit** `git commit -m "Exam archive keeps each exercise's folder"`

### Task 5: Sync understands exercise folders

**Files:**
- Modify: `examshell/sync.py` (`_solution_files`, `_merge_solutions`, `_backup_solution`, `mark_removed`, the module docstring, `REPO_README`)
- Test: `tests/test_sync.py`; Docs: `docs/sync.md`, `docs/sync.de.md`

**Interfaces:**
- `_solution_files(folder: str) -> Set[str]` returns `"<exercise>/<file>"` keys: one directory level, skipping `layout.SKIP_DIRS` and names starting with `.`; files with `SOLUTION_EXTS`.
- `_safe_key(key: str) -> bool` — exactly two parts split on `/`, neither empty, `.`, `..` or starting with `.`, no `os.sep`/`\\` inside a part. Replaces the `basename(name) != name` guard.
- Manifest keys `"<slot>/<exercise>/<file>"`. A remote flat entry `solutions/<slot>/<ex>.<ext>` is moved in the repo copy to the folder form (manifest key renamed) before merging when the folder form is absent there.

- [ ] **Step 1: Write failing tests:** update `test_solutions_and_history_travel_between_devices` and the other solution tests to the folder layout; add `test_nested_solution_round_trips`, `test_flat_remote_entry_is_migrated`, `test_remote_traversal_is_skipped`, `test_archive_folder_is_not_synced`, `test_migrate_then_sync_records_no_removal`.
- [ ] **Step 2: Run** `.venv/bin/python -m unittest tests.test_sync` — expect failures.
- [ ] **Step 3: Implement**; update both sync docs (layout, "update every device").
- [ ] **Step 4: Run** `make unit` — expect OK.
- [ ] **Step 5: Commit** `git commit -m "Sync: solutions travel as <exercise>/<file>"`

### Task 6: Checklist at exam start, docs, changelog

**Files:**
- Modify: `examshell/shell_common.py:752-770` (`exam_mode` notes), `examshell/tui/app.py` (`ExamScreen.after_login` notes, ~line 935), `README.md`, `docs/python.md`, `docs/c.md`, `docs/features.md`, `CHANGELOG.md`; regenerate `docs/img/*.svg` with `.venv/bin/python tools/screenshots.py`
- Test: `tests/test_shell_common.py`, `tests/test_tui_app.py`

**Interfaces:**
- Consumes: `layout.checklist(path)` with `path = shell_common.solution_path(sh, <first exercise>, cfg)` — shown once after login, before level 1. Under FILE_MISSING it already appears via `missing_detail` (Task 1). Nowhere else.

- [ ] **Step 1: Write failing tests:** `test_exam_start_shows_checklist` (line-based: captured stdout contains `"push the whole folder"` once), `test_tui_exam_start_shows_checklist`, `test_checklist_not_shown_on_passing_grade`.
- [ ] **Step 2: Run** — expect failures.
- [ ] **Step 3: Implement**; update the docs' paths (`rendu/<exercise>/<exercise>.py`, `c_rendu/<exercise>/<exercise>.c`) and add the CHANGELOG entry (Changed: folders; Added: checklist, migration).
- [ ] **Step 4: Run** `make unit`, `make c-test`, `make lint`, `make check` — all OK; regenerate screenshots.
- [ ] **Step 5: Commit** `git commit -m "Remind of folder, push and save at exam start; docs for the new layout"`

### Task 7: Manual run

- [ ] **Step 1:** In a scratch copy (`git worktree add`), with `EXAMSHELL_HOME=$(mktemp -d)`: put a flat `rendu/py_inter.py`, run `make RENDU=/tmp/x/rendu` in a pty, check the migration notice, the folder path in the subject pane, `t`/`e`/`g`, the checklist at exam start, and a FILE_MISSING message. Same for C (`c_rendu/`).
- [ ] **Step 2:** Report what was seen; fix anything found under the owning task.
