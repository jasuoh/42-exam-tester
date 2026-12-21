# -*- coding: utf-8 -*-
"""Tests for the Learn guide loader."""
from __future__ import annotations

import unittest

from examshell import guides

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
        self.assertIn("ex.txt:1", str(ctx.exception))

    def test_unknown_directive_is_an_error(self) -> None:
        with self.assertRaises(guides.GuideError) as ctx:
            guides.parse_guide("ex", "## A\n? q\nnote: oops\n")
        self.assertIn("ex.txt:3", str(ctx.exception))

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

    def test_concept_page(self) -> None:
        c = guides.parse_concept("n", "# Title\n\nbody\n  code\n")
        self.assertEqual((c.title, c.body), ("Title", ["body", "  code"]))
        with self.assertRaises(guides.GuideError):
            guides.parse_concept("n", "no title\n")

    def test_missing_file_is_none(self) -> None:
        self.assertIsNone(guides.load_guide("no_such_exercise_xyz"))
        self.assertIsNone(guides.load_concept("no-such-concept-xyz"))


if __name__ == "__main__":
    unittest.main()
