# Learn Guides (Python Ranks 03/04) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A **Learn** entry at the top of the menu, step-by-step guides (question first, reveal on space, optional predict) for the 21 exam exercises of Python Ranks 03 and 04, shared concept pages, and a two-rung hint ladder in Practice/Learn — nothing of it in the exam.

**Architecture:** Plain-text guides in `examshell/guides/` (concepts in `examshell/guides/concepts/`) parsed by a pure, unit-tested loader `examshell/guides.py`. The TUI gets a `GuideScreen` and a `LearnScreen` picker; `shell_common.record()` asks the guide's ladder before the existing bank hint. Content is drafted in a pilot (2 guides), reviewed by the maintainer in the app, then the other 19.

**Tech Stack:** Python 3.8+ (loader), Textual (screens, 3.9+), `unittest`.

**Spec:** `docs/superpowers/specs/2026-12-20-learning-mode-design.md`

## Global Constraints

- Python 3.8 compatible loader (`from __future__ import annotations`, `typing.List`/`Optional`); TUI code 3.9+.
- 79 columns, `make lint` clean, typed tests; no new dependencies.
- Tests never touch the real `~/.examshell` (patch `settings.DATA_DIR`/`CONFIG_PATH`, `stats.DATA_DIR`/`STATS_PATH`).
- **Nothing in the exam:** no guide, ladder, concept page or offer while an exam runs (AGENTS.md: comfort belongs in Practice).
- **No solution code:** guide and concept code shows the concept on other data, never a function solving the exercise.
- Scope: the `standard` exercises of Rank 03 (14) and Rank 04 (7). Not Extra, not Rank 05, not C.
- Guides English only; lines ≤ 80 columns, no trailing spaces.
- Menu: **Learn · Exam · Practice · Progress · Switch exam · Quit**; `AGENTS.md`'s "Five menu entries" rule updated to six in the same commit.
- Ladder: rung 1 after the 2nd consecutive fail, rung 2 from the 3rd (`hints.STUCK_THRESHOLD == 3`).

## Guide file format (refines the spec's sketch; the `## hints` block uses sections so hint text may contain any character; Markdown since Task 4b)

````
concepts: tuple-comparison, sorting-by-hand

## What does it really ask?
? question line(s), shown first
body lines, Markdown, revealed on space
```python
code in fences (``` or ~~~), kept verbatim, never a directive
```
predict: (3, "b") < (3, "a") = False
see: sorting-by-hand

## hints
[only differs in case]
1: where it fails
2: which idea it touches
[default]
1: ...
2: ...
````

Concept page: first line `# <Title>`, then Markdown (same `?` / `predict:` rules not supported — plain reading).

## Review Focus

1. **A guide that leaks the solution** — no automated check can judge it; every guide is read by the maintainer in the app before merge (Task 6 pilot gate, Task 7).
2. **The exam path** — opening an exercise from the exam must never offer a guide, and a failing exam grade must never carry a ladder hint even after many fails. (Task 4 test `test_exam_never_offers_a_guide`, Task 5 test `test_no_ladder_in_exam`.)
3. **A malformed or missing guide file** (typo after a later edit) — the app must fall back to the bank hint and the plain Practice screen, not crash; `GuideError` is caught at the screen boundary. (Task 3 test `test_broken_guide_falls_back`.)
4. **Predict answers typed loosely** (`true`, ` True `) — compared case-insensitively after trimming. (Task 1 test `test_predict_matches_loosely`.)
5. **The first-open offer repeating** — asked once per exercise per device, remembered even if the student says no. (Task 4 test `test_offer_is_asked_once`.)

---

### Task 1: Guide loader

**Files:**
- Create: `examshell/guides.py`
- Test: `tests/test_guides.py`

**Interfaces:**
- Produces:
  - `class GuideError(ValueError)` — message names the file and line.
  - `class Step(NamedTuple): title: str; question: List[str]; body: List[str]; predict: Optional[Tuple[str, str]]; see: List[str]`
  - `class Guide(NamedTuple): exercise: str; concepts: List[str]; steps: List[Step]; hints: Dict[str, List[str]]` (label → rungs in order)
  - `class Concept(NamedTuple): name: str; title: str; body: List[str]`
  - `GUIDES_DIR: str` (`examshell/guides`), `CONCEPTS_DIR: str`
  - `parse_guide(exercise: str, text: str) -> Guide` (raises `GuideError`)
  - `parse_concept(name: str, text: str) -> Concept`
  - `load_guide(exercise: str) -> Optional[Guide]` (None when no file)
  - `load_concept(name: str) -> Optional[Concept]`
  - `predict_ok(expected: str, answer: str) -> bool` (trim + casefold)

- [ ] **Step 1: Write failing tests:** `test_parses_steps_questions_and_body` (2 steps; first `question == ["question line"]`; indented body line kept with its indentation), `test_predict_and_see`, `test_hints_sections_in_order` (`hints["default"] == ["a", "b"]`), `test_step_without_question_is_an_error`, `test_unknown_directive_is_an_error`, `test_predict_matches_loosely` (`predict_ok("False", " false ")`), `test_missing_file_is_none`.
- [ ] **Step 2: Run** `.venv/bin/python -m unittest tests.test_guides` — expect ImportError.
- [ ] **Step 3: Implement** the loader (line-based state machine; `## hints` must be last).
- [ ] **Step 4: Run** — expect OK; `make lint`.
- [ ] **Step 5: Commit** `git commit -m "Guides: loader for exercise guides and concept pages"`

### Task 2: Pilot content and packaging

**Files:**
- Create: `examshell/guides/py_cryptic_sorter.md`, `examshell/guides/py_merge_sorted_lists.md`, `examshell/guides/concepts/{tuple-comparison,stable-sort,sorting-by-hand,two-pointers}.md`
- Modify: `pyproject.toml` (`[tool.setuptools.package-data] examshell = ["subjects/*/*.txt", "guides/*.md", "guides/concepts/*.md"]`)
- Test: `tests/test_guides.py`

**Interfaces:**
- Produces: `guides.IN_SCOPE: FrozenSet[str]` — the standard exercise names of Rank 03 and Rank 04 (built from `exam_bank.EXERCISES` and `exam_bank_r04.EXERCISES`).

- [ ] **Step 1: Write failing content tests:** `test_every_guide_file_is_in_scope`, `test_every_guide_parses`, `test_every_reference_resolves` (`concepts:` and `see:` name existing concept files), `test_every_concept_is_used`, `test_lines_fit_and_have_no_trailing_space`, `test_guides_never_define_the_exercise_function` (no line matching `def <exercise function>(`).
- [ ] **Step 2: Run** — expect failures (no files yet).
- [ ] **Step 3: Write the two guides and four concepts.** `py_cryptic_sorter` steps: *What does it really ask?* · *One comparison instead of three* (predict `(3, "b") < (3, "a") = False`) · *Is the third key needed?* · *Sorting without sorted()* (`see: sorting-by-hand`; bubble/insertion sort on plain integers). Ladder entries for `only differs in case`, `empty list`, `default`. `py_merge_sorted_lists`: walking two lists with two indices (`see: two-pointers`), what happens when one runs out, empty inner lists.
- [ ] **Step 4: Run** `make unit` — expect OK.
- [ ] **Step 5: Commit** `git commit -m "Guides: pilot for py_cryptic_sorter and py_merge_sorted_lists"`

### Task 3: Guide screen

**Files:**
- Modify: `examshell/tui/app.py` (new `GuideScreen(AppScreen[None])`), `examshell/tui/render.py` (`guide_step_view`)
- Test: `tests/test_tui_render.py`, `tests/test_tui_app.py`

**Interfaces:**
- `render.guide_step_view(guide: Guide, index: int, revealed: bool, answer: Optional[str]) -> Group` — header `"step {i} of {n}"`, title, question; body and `see:` hint only when `revealed`; predict line shows `✔`/`✖` and the expected value once answered.
- `GuideScreen(ex_name: str, guide: Guide)` — subject pane on top (reuse `SplitScreen`'s subject rendering), guide below. Bindings: `space` reveal / next step, `b` back, `c` open the step's concept (a `HelpModal`-style modal with `Concept.body`), `escape` → replace itself with `PracticeScreen(ex_name, mode="learn")`. A step with `predict` opens `PromptModal("Your answer", "")` on space before revealing.
- Broken guide: callers catch `GuideError` and open `PracticeScreen` with a warning notify.

- [ ] **Step 1: Write failing tests:** `test_step_hides_body_until_revealed` (render), `test_predict_shows_verdict` (render), pilot `test_space_walks_through_the_guide` (cryptic_sorter, reaches last step, esc lands on `PracticeScreen`), `test_concept_opens_and_closes`, `test_broken_guide_falls_back` (patch `guides.load_guide` to raise `GuideError`).
- [ ] **Step 2: Run** `.venv/bin/python -m unittest tests.test_tui_render tests.test_tui_app` — expect failures.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `make unit` — expect OK.
- [ ] **Step 5: Commit** `git commit -m "TUI: guide screen — question first, reveal on space"`

### Task 4: Learn in the menu, first-open offer, `l` in Practice

**Files:**
- Modify: `examshell/tui/app.py` (`MenuScreen.refresh_menu`, `on_option_list_option_selected`, new `LearnScreen`, `PracticeScreen` binding `l`), `examshell/settings.py` (`PERSISTABLE_KEYS += ("guides_seen",)`), `AGENTS.md` (six menu entries), `examshell/shell_common.py` (accept `mode="learn"` wherever `"practice"` is accepted; recorded in stats as `"learn"`)
- Test: `tests/test_tui_app.py`

**Interfaces:**
- Menu items in this order: `("learn", "Learn", "guided exercises — understand before you write")` first, then the existing five. Learn is shown only when the current tester has guides (`any(guides.load_guide(n) for n in IN_SCOPE ∩ sh.ALL_EXERCISES)`); C and Rank 05 keep five entries.
- `LearnScreen` — a `PickerScreen` with one pool, `IN_SCOPE` exercises of the current rank that have a guide file, level order; a row marks `guide read` (in `guides_seen`) and `passed`. Enter opens `GuideScreen`.
- `seen_guide(name: str) -> bool` / `mark_guide_seen(name: str) -> None` in `examshell/guides.py`, stored in config key `guides_seen` (list).
- First open from Practice of an exercise with a guide not yet in `guides_seen`: `ConfirmModal("Walk through what this exercise wants first?")`; either answer marks it seen. Never from `ExamScreen`.
- `l` in `PracticeScreen` opens the guide when one exists (else notify "no guide for this exercise yet").

- [ ] **Step 1: Write failing tests:** `test_learn_is_first_menu_entry`, `test_no_learn_entry_for_c`, `test_learn_lists_only_guided_exercises`, `test_offer_is_asked_once`, `test_exam_never_offers_a_guide`, `test_l_reopens_the_guide`.
- [ ] **Step 2: Run** — expect failures.
- [ ] **Step 3: Implement**; update `AGENTS.md`.
- [ ] **Step 4: Run** `make unit` — expect OK.
- [ ] **Step 5: Commit** `git commit -m "TUI: Learn first in the menu, guide offered on first open"`

### Task 5: Hint ladder

**Files:**
- Modify: `examshell/hints.py` (`ladder_hint`), `examshell/shell_common.py:252-271` (`record`)
- Test: `tests/test_examshell.py` (`GradeExerciseHintTests`), `tests/test_shared.py`

**Interfaces:**
- `hints.ladder_hint(guide: Guide, report: Report, streak: int) -> Optional[str]` — None when `streak < 2` or the guide has no hints; key = the first `" · "`-separated part of `case_labels.describe(report.failures[0])` that is a key of `guide.hints`, else `"default"`; rung = `guide.hints[key][min(streak - 2, len - 1)]`; no failures (fatal) → `"default"`.
- `record()`: outside the exam, `streak = stats.consecutive_fails(...)`; hint = `ladder_hint(...)` when a guide exists, else today's `hint_for` at `STUCK_THRESHOLD`.

- [ ] **Step 1: Write failing tests:** `test_no_hint_after_one_fail`, `test_rung_one_after_two_fails`, `test_rung_two_from_three_fails`, `test_label_specific_rung_wins_over_default`, `test_falls_back_to_bank_hint_without_guide`, `test_no_ladder_in_exam` (5 fails in `mode="exam"` → hint None).
- [ ] **Step 2: Run** — expect failures.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `make unit` — expect OK.
- [ ] **Step 5: Commit** `git commit -m "Hints: a two-rung ladder from the exercise's guide"`

### Task 6: Progress, docs, pilot review gate

**Files:**
- Modify: `examshell/tui/render.py` (progress rows: `guide read` marker), `README.md` (Learn paragraph, key `l`), `docs/features.md`, `docs/python.md`, `CHANGELOG.md` (Added, marked beta); regenerate `docs/img/*.svg`
- Test: `tests/test_tui_render.py`

- [ ] **Step 1: Write failing test** `test_progress_marks_guide_read`.
- [ ] **Step 2: Run** — expect failure. **Step 3: Implement** + docs. **Step 4:** `make unit`, `make lint`, `make check` — OK.
- [ ] **Step 5: Commit** `git commit -m "Learn: progress marker and docs"`
- [ ] **Step 6: Pilot gate** — run the app in a pty with `EXAMSHELL_HOME=$(mktemp -d)`, walk both pilot guides, share screenshots with the maintainer. **Stop until the maintainer approves the pilot's tone, length and the no-solution line.**

### Task 7: The other 19 guides

**Files:**
- Create: `examshell/guides/<exercise>.md` for the remaining Rank 03 (12) and Rank 04 (6) standard exercises; concept pages they need (e.g. `stack`, `base-conversion`, `recursion-and-backtracking`, `sliding-window`, `graph-traversal`, `matrix-indexing`)
- Test: `tests/test_guides.py`

- [ ] **Step 1: Write failing test** `test_every_in_scope_exercise_has_a_guide` (`set(guide files) == IN_SCOPE`).
- [ ] **Step 2: Run** — expect failure listing 19 names.
- [ ] **Step 3: Write the guides**, one commit per rank level, following the approved pilot.
- [ ] **Step 4: Run** `make unit`, `make lint` — OK.
- [ ] **Step 5: Commit** per level, e.g. `git commit -m "Guides: Rank 03 level 2"`; maintainer reviews each in the PR.
