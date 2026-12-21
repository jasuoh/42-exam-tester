# Learn — guided exercises for Python Ranks 03 and 04 — design

Status: approved approach, design for review · 2026-12-20 · beta feature

## Why

Students drill exercises without understanding the idea behind them, then
meet a variation in the exam. The maintainer wants learning to come
first: before writing, a student is walked through what the exercise
really asks and the theory behind it, by questions they think about
themselves — then left alone to write it. When they get stuck, hints
point at *where* they fail, never at the answer.

## Scope

The exercises the exam can draw: Rank 03's 14 and Rank 04's 7 (21
guides). Not Rank 03's 30 Extra exercises, not Rank 05, not C — later,
if this works.

## Goals

- **Learn** is the first entry of the menu; Exam stays available from
  day one.
- The first time an exercise is opened (Learn or Practice), the guide is
  offered: "Walk through what this exercise wants? (y/n)".
- A guide is a short sequence of steps. Each step asks a question first;
  a key reveals the idea. Steps may show small code examples of the
  *concept* (tuple comparison, a bubble sort on plain numbers) — never
  the exercise's own code.
- Optional **predict** steps: the student answers (e.g. True/False, or a
  value) before the reveal, only where an idea is easy to get wrong.
- Shared **concept pages** (stable sorting, comparing tuples, two
  pointers, a stack for brackets, …) written once, linked from every
  guide that needs them.
- **Hint ladder in Practice/Learn:** after the 2nd failed grade in a row
  the first rung (where it fails), after the 3rd the second rung (which
  idea it touches), chosen by the failing test's edge-case label when the
  guide has a hint for it. Never a bottom-out rung with code.

## Non-goals

- Translations of guides (English first; the subjects' mechanism can
  carry them later).
- Anything in the exam: no guide, no ladder, no concept page while an
  exam runs (AGENTS.md: comfort belongs in Practice).
- Checking that a student "completed" a guide before allowing the exam.

## Anti-goals

- A guide or hint that amounts to the solution. Concept code is
  generic; guide review checks this per guide.
- Walls of text — steps are a few lines each.

## Approaches considered

1. **Guide files next to the subjects + shared concept pages** — chosen.
   Plain text the maintainer can write and review; mirrors
   `examshell/subjects/`.
2. **Guides inside the bank entries** — bank files are already
   700–2,700 lines; prose in Python strings is hard to review.
3. **Concept library only** — loses the exercise-specific walk-through,
   which is the core of the idea.

Research behind the shape (graduated hints without bottom-out, subgoal
labels, problem-solving before instruction, PRIMM's predict) is
summarised in the conversation of 2026-12-20.

## The design

### Files

```
examshell/guides/<exercise>.md           one per exercise in scope
examshell/guides/concepts/<concept>.md   shared concept pages
```

Packaged like the subjects (`pyproject.toml` package-data).

### Guide format (Markdown)

````
concepts: tuple-comparison, stable-sort, sorting-by-hand

## What does it really ask?
? Three rules and "keep equal strings in order". Which rule matters
? most, and what does "equal" mean here?
Length first, then the word ignoring case, then vowels. "Equal" means
equal after all three — then input order decides.

## One comparison instead of three
? Do you need three separate checks?
Python compares tuples left to right:
```
(3, "cat") < (3, "dog")    -> True
```
predict: (3, "b") < (3, "a")  = False

## Is the third key needed?
? Two words are equal ignoring case. Can their vowel counts differ?
No — same letters, same vowels. ...

## Sorting without sorted()
see: sorting-by-hand

## hints
empty list: 1: ... | 2: ...
only differs in case: 1: ... | 2: ...
default: 1: ... | 2: ...
````

- Guides and concept pages are Markdown (`.md`, 2026-12-21): code and
  traces go in fenced blocks, kept verbatim and never read as
  directives; the app renders questions, bodies and concept pages.
- `## <title>` starts a step; the title is its subgoal label.
- Lines starting `? ` are the question, shown first; the rest is revealed
  on space.
- `predict: <expression> = <answer>` asks for an answer before the
  reveal (compared as trimmed text).
- `see: <concept>` links a concept page (opened with a key, back with
  esc).
- `## hints` (last, not shown as a step) holds the ladder, keyed by
  `case_labels` text or `default`.

A loader (`examshell/guides.py`, pure, unit-tested) parses this into a
typed structure; a test checks every in-scope exercise has a guide,
every `see:`/`concepts:` names an existing page, every predict has an
answer, lines ≤ 80 columns.

### Screens

- **Menu:** Learn · Exam · Practice · Progress · Switch exam · Quit (six
  entries — maintainer-approved change to the five-entry rule; AGENTS.md
  updated).
- **Learn:** the exercise picker, filtered to the in-scope exercises,
  in level order, each marked guide read / passed.
- **Guide screen:** subject on top as today, the guide below. Keys:
  space reveal/next · b back · c concept page · esc start writing (to
  the Practice screen of that exercise).
- **First open:** a y/n prompt offers the guide; the answer is remembered
  per exercise in stats, so it is asked once.
- In Practice, `l` reopens the guide for the current exercise.

### Hint ladder

`hints.hint_for` gains the guide ladder as first source; threshold for
rung 1 is 2 consecutive fails, rung 2 at 3 (today's `STUCK_THRESHOLD`).
Existing bank hints stay as the fallback when a guide has no ladder
entry.

### Progress

Progress shows per exercise: guide read · practised · passed in an exam.

## Constraints

Python 3.8 for the loader (the TUI needs 3.9); 79 columns; `mypy
--strict`; no new dependencies; tests never touch `~/.examshell`.

## Content

21 guides plus the concept pages they need. Claude drafts them; the
maintainer reviews each for accuracy and for "no solution". Pilot first:
`py_cryptic_sorter` and one Rank 04 exercise, reviewed in the app,
before writing the rest.

## Left to the builder

Concept page list beyond the pilot; exact key letters if one clashes;
how "guide read" is stored in stats; ladder wording per guide.
