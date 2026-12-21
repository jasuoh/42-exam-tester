# -*- coding: utf-8 -*-
"""Tests for the Learn guide loader."""
from __future__ import annotations

import os
import re
import tempfile
import unittest
from typing import Dict, List, Set
from unittest import mock

from examshell import (
    case_labels,
    exam_bank,
    exam_bank_r04,
    guides,
    settings,
)
from examshell.grader import Failure

GUIDE = """\
concepts: tuple-comparison, sorting-by-hand

## First
? question line
body line
    indented()

second paragraph
predict: (3, "b") < (3, "a") = False
see: sorting-by-hand
see: other

## Second
? another
text

## hints
[only differs in case]
1: where it fails
2: which idea
[default]
1: a
2: b
"""


class GuideTests(unittest.TestCase):
    def test_parses_steps_questions_and_body(self) -> None:
        g = guides.parse_guide("ex", GUIDE)
        self.assertEqual(g.concepts, ["tuple-comparison",
                                      "sorting-by-hand"])
        self.assertEqual(len(g.steps), 2)
        s = g.steps[0]
        self.assertEqual(s.title, "First")
        self.assertEqual(s.question, ["question line"])
        self.assertEqual(s.body[:2], ["body line", "    indented()"])
        self.assertEqual(g.steps[1].body, ["text"])

    def test_predict_and_see(self) -> None:
        s = guides.parse_guide("ex", GUIDE).steps[0]
        self.assertEqual(s.predict, ('(3, "b") < (3, "a")', "False"))
        self.assertEqual(s.see, ["sorting-by-hand", "other"])

    def test_hints_sections_in_order(self) -> None:
        g = guides.parse_guide("ex", GUIDE)
        self.assertEqual(g.hints["default"], ["a", "b"])
        self.assertEqual(g.hints["only differs in case"],
                         ["where it fails", "which idea"])

    def test_step_without_question_is_an_error(self) -> None:
        with self.assertRaises(guides.GuideError) as ctx:
            guides.parse_guide("ex", "## A\njust text\n")
        self.assertIn("ex.md:1", str(ctx.exception))

    def test_unknown_directive_is_an_error(self) -> None:
        with self.assertRaises(guides.GuideError) as ctx:
            guides.parse_guide("ex", "## A\n? q\nnote: oops\n")
        self.assertIn("ex.md:3", str(ctx.exception))

    def test_question_after_body_is_an_error(self) -> None:
        with self.assertRaises(guides.GuideError):
            guides.parse_guide("ex", "## A\n? q\ntext\n? late\n")

    def test_hints_must_be_last(self) -> None:
        with self.assertRaises(guides.GuideError):
            guides.parse_guide(
                "ex", "## A\n? q\n## hints\n[d]\n1: x\n## B\n? q\n")

    def test_predict_splits_on_last_equals(self) -> None:
        s = guides.parse_guide(
            "ex", "## A\n? q\npredict: 1 = 1 = True\n").steps[0]
        self.assertEqual(s.predict, ("1 = 1", "True"))

    def test_predict_matches_loosely(self) -> None:
        self.assertTrue(guides.predict_ok("False", " false "))
        self.assertFalse(guides.predict_ok("False", "true"))

    def test_string_predicts_match_exactly_in_any_quotes(self) -> None:
        self.assertTrue(guides.predict_ok('"hI"', "hI"))
        self.assertTrue(guides.predict_ok('"hI"', "'hI'"))
        self.assertTrue(guides.predict_ok('"hI"', ' "hI" '))
        self.assertFalse(guides.predict_ok('"hI"', '"Hi"'))
        self.assertFalse(guides.predict_ok('"hI"', "HI"))

    def test_concept_page(self) -> None:
        c = guides.parse_concept("n", "# Title\n\nbody\n  code\n")
        self.assertEqual((c.title, c.body), ("Title", ["body", "  code"]))
        with self.assertRaises(guides.GuideError):
            guides.parse_concept("n", "no title\n")

    def test_fenced_code_is_kept_verbatim(self) -> None:
        text = ("## A\n? q\nbefore\n```python\nsee: x\n## y\n"
                "? not a question\n    indented = 1\n```\nafter\n")
        s = guides.parse_guide("ex", text).steps[0]
        self.assertEqual(s.body, ["before", "```python", "see: x", "## y",
                                  "? not a question", "    indented = 1",
                                  "```", "after"])
        self.assertEqual((s.see, len(guides.parse_guide("ex", text).steps)),
                         ([], 1))

    def test_a_fence_closes_only_on_a_bare_fence(self) -> None:
        text = "## A\n? q\n```\n```python\nsee: x\n````\nsee: y\n"
        s = guides.parse_guide("ex", text).steps[0]
        self.assertEqual(s.body[-2:], ["see: x", "````"])
        self.assertEqual(s.see, ["y"])

    def test_tilde_fences_are_code_too(self) -> None:
        text = "## A\n? q\n~~~\nsee: x\n```\n~~~\nsee: y\n"
        s = guides.parse_guide("ex", text).steps[0]
        self.assertEqual(s.body, ["~~~", "see: x", "```", "~~~"])
        self.assertEqual(s.see, ["y"])
        with self.assertRaises(guides.GuideError):
            guides.parse_guide("ex", "## A\n? q\n~~~python\nx\n```\n")

    def test_unclosed_fence_is_an_error(self) -> None:
        with self.assertRaises(guides.GuideError) as ctx:
            guides.parse_guide("ex", "## A\n? q\ntext\n```\ncode\n")
        self.assertIn("ex.md:4", str(ctx.exception))
        self.assertIn("fence", str(ctx.exception))
        with self.assertRaises(guides.GuideError) as ctx:
            guides.parse_concept("n", "# T\n\n```python\nx = 1\n")
        self.assertIn("n.md:3", str(ctx.exception))

    def test_concept_page_keeps_fenced_comments(self) -> None:
        c = guides.parse_concept(
            "n", "# Title\n\n```python\n# a comment\n```\n")
        self.assertEqual(c.body, ["```python", "# a comment", "```"])
        with self.assertRaises(guides.GuideError) as ctx:
            guides.parse_concept("n", "no title\n")
        self.assertIn("n.md:1", str(ctx.exception))

    def test_missing_file_is_none(self) -> None:
        self.assertIsNone(guides.load_guide("no_such_exercise_xyz"))
        self.assertIsNone(guides.load_concept("no-such-concept-xyz"))

    def test_unreadable_file_is_a_guide_error(self) -> None:
        # the screens catch only GuideError: a file that isn't UTF-8 or
        # can't be read must fall back like a malformed one, not crash
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "py_x.md")
            with open(path, "wb") as fh:
                fh.write(b"## step\n? \xff\xfe\n")
            with mock.patch.object(guides, "GUIDES_DIR", tmp):
                with self.assertRaisesRegex(guides.GuideError, "py_x.md"):
                    guides.load_guide("py_x")
            os.mkdir(os.path.join(tmp, "py_dir.md"))
            with mock.patch.object(guides, "GUIDES_DIR", tmp):
                with self.assertRaisesRegex(guides.GuideError, "py_dir"):
                    guides.load_guide("py_dir")


def _md_files(folder: str) -> List[str]:
    return sorted(os.path.join(folder, f) for f in os.listdir(folder)
                  if f.endswith(".md"))


def _names(folder: str) -> List[str]:
    return [os.path.basename(p)[:-3] for p in _md_files(folder)]


def _banks() -> Dict[str, Dict[str, object]]:
    merged: Dict[str, Dict[str, object]] = {}
    merged.update(exam_bank.EXERCISES)
    merged.update(exam_bank_r04.EXERCISES)
    return merged


class GuideContentTests(unittest.TestCase):
    """The shipped guides and concept pages, read from disk."""

    def test_in_scope_is_the_standard_exercises(self) -> None:
        self.assertEqual(len(guides.IN_SCOPE), 21)
        self.assertIn("py_cryptic_sorter", guides.IN_SCOPE)
        self.assertIn("py_merge_sorted_lists", guides.IN_SCOPE)

    def test_every_in_scope_exercise_has_a_guide(self) -> None:
        self.assertEqual(set(_names(guides.GUIDES_DIR)), guides.IN_SCOPE)

    def test_every_guide_file_is_in_scope(self) -> None:
        names = _names(guides.GUIDES_DIR)
        self.assertTrue(names)
        for name in names:
            self.assertIn(name, guides.IN_SCOPE)

    def test_every_guide_parses(self) -> None:
        for name in _names(guides.GUIDES_DIR):
            g = guides.load_guide(name)
            assert g is not None
            self.assertTrue(g.steps, name)
            self.assertIn("default", g.hints, name)

    def test_every_reference_resolves(self) -> None:
        for name in _names(guides.GUIDES_DIR):
            g = guides.load_guide(name)
            assert g is not None
            refs = list(g.concepts)
            for step in g.steps:
                refs.extend(step.see)
            for ref in refs:
                self.assertIsNotNone(guides.load_concept(ref),
                                     "%s -> %s" % (name, ref))

    def test_every_concept_is_used(self) -> None:
        used: Set[str] = set()
        for name in _names(guides.GUIDES_DIR):
            g = guides.load_guide(name)
            assert g is not None
            used.update(g.concepts)
            for step in g.steps:
                used.update(step.see)
        for concept in _names(guides.CONCEPTS_DIR):
            self.assertIn(concept, used)
            self.assertIsNotNone(guides.load_concept(concept))

    def test_lines_fit_and_have_no_trailing_space(self) -> None:
        paths = (_md_files(guides.GUIDES_DIR)
                 + _md_files(guides.CONCEPTS_DIR))
        for path in paths:
            with open(path, encoding="utf-8") as fh:
                for no, line in enumerate(fh.read().splitlines(), 1):
                    where = "%s:%d" % (os.path.basename(path), no)
                    self.assertLessEqual(len(line), 80, where)
                    self.assertEqual(line, line.rstrip(), where)
                    self.assertNotIn("\t", line, where)

    def test_code_is_fenced(self) -> None:
        # Markdown reads an indented line as code and joins the lines of
        # a paragraph: code goes in fences, never indented, and a fence
        # says python (code) or nothing (a trace or a table)
        paths = (_md_files(guides.GUIDES_DIR)
                 + _md_files(guides.CONCEPTS_DIR))
        for path in paths:
            with open(path, encoding="utf-8") as fh:
                fence = False
                for no, line in enumerate(fh.read().splitlines(), 1):
                    where = "%s:%d" % (os.path.basename(path), no)
                    if line.startswith("```"):
                        if not fence:
                            self.assertIn(line, ("```", "```python"), where)
                        fence = not fence
                    elif not fence:
                        self.assertFalse(line.startswith(" "), where)
                self.assertFalse(fence, path)

    def test_no_prose_line_starts_a_markdown_block(self) -> None:
        # questions and bodies reflow as Markdown: a prose line starting
        # with "- ", "1. ", "# ", "> " ... would turn into a list, a
        # heading or a quote.  The guides use none on purpose.
        marker = re.compile(r"^(?:[-*+] |\d+[.)] |#+ |> )")
        paths = (_md_files(guides.GUIDES_DIR)
                 + _md_files(guides.CONCEPTS_DIR))
        for path in paths:
            concept = os.path.dirname(path) == guides.CONCEPTS_DIR
            with open(path, encoding="utf-8") as fh:
                lines = fh.read().splitlines()
            fence = False
            for no, line in enumerate(lines, 1):
                where = "%s:%d" % (os.path.basename(path), no)
                if line.startswith(("```", "~~~")):
                    fence = not fence
                    continue
                if fence or (concept and no == 1):
                    continue
                if not concept:
                    if line.strip().casefold() == "## hints":
                        break  # rungs are plain text, never Markdown
                    if line.startswith("## "):
                        continue  # a step's title
                    if line.startswith("? "):
                        line = line[2:]  # the question is Markdown
                self.assertIsNone(marker.match(line), where)

    def test_guides_never_define_the_exercise_function(self) -> None:
        functions = [str(e["function"]) for n, e in _banks().items()
                     if n in guides.IN_SCOPE]
        defs = re.compile(r"\bdef\s+(%s)\s*\(" % "|".join(functions))
        paths = (_md_files(guides.GUIDES_DIR)
                 + _md_files(guides.CONCEPTS_DIR))
        for path in paths:
            with open(path, encoding="utf-8") as fh:
                self.assertIsNone(defs.search(fh.read()), path)

    def test_ladder_keys_are_labels_the_cases_produce(self) -> None:
        banks = _banks()
        for name in _names(guides.GUIDES_DIR):
            g = guides.load_guide(name)
            assert g is not None
            cases = banks[name]["cases"]
            assert isinstance(cases, list)
            real = {"default"}
            for args in cases:
                label = case_labels.describe(Failure(args, None, None))
                real.update(p for p in label.split(" · ") if p)
            for key, rungs in g.hints.items():
                self.assertIn(key, real, "%s [%s]" % (name, key))
                self.assertEqual(len(rungs), 2, "%s [%s]" % (name, key))


class SeenTests(unittest.TestCase):
    """guides_seen in config.json: the first-open offer is asked once."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for name, value in (
            ("DATA_DIR", tmp.name),
            ("CONFIG_PATH", os.path.join(tmp.name, "config.json")),
        ):
            patcher = mock.patch.object(settings, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_mark_and_seen(self) -> None:
        settings.update_config("rank", "04")
        self.assertFalse(guides.seen_guide("py_cryptic_sorter"))
        guides.mark_guide_seen("py_cryptic_sorter")
        guides.mark_guide_seen("py_cryptic_sorter")
        self.assertTrue(guides.seen_guide("py_cryptic_sorter"))
        self.assertFalse(guides.seen_guide("py_inter"))
        self.assertEqual(
            settings.load_config(),
            {"rank": "04", "guides_seen": ["py_cryptic_sorter"]},
        )

    def test_a_garbled_list_is_read_as_empty(self) -> None:
        settings.save_config({"guides_seen": "py_cryptic_sorter"})
        self.assertFalse(guides.seen_guide("py_cryptic_sorter"))
        guides.mark_guide_seen("py_inter")
        self.assertEqual(settings.load_config()["guides_seen"], ["py_inter"])

    def test_has_guide(self) -> None:
        self.assertTrue(guides.has_guide("py_cryptic_sorter"))
        self.assertFalse(guides.has_guide("ft_putstr"))  # not in scope
        # an in-scope exercise without a file: a folder with one guide
        with tempfile.TemporaryDirectory() as tmp:
            open(os.path.join(tmp, "py_inter.md"), "w").close()
            with mock.patch.object(guides, "GUIDES_DIR", tmp):
                self.assertTrue(guides.has_guide("py_inter"))
                self.assertFalse(guides.has_guide("py_anagram"))


if __name__ == "__main__":
    unittest.main()
