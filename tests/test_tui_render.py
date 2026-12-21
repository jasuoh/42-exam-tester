#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""examshell/tui/render.py — the full-screen UI's rich renderables. Needs only
rich (not Textual), so these run wherever rich is installed."""

from __future__ import annotations

import io
import unittest
from unittest import mock
from typing import Any, cast

try:
    from rich.console import Console
    from examshell.tui import render

    HAVE_RICH = True
except ImportError:  # pragma: no cover
    HAVE_RICH = False

from examshell import guides
from examshell.grader import Failure, Report
from examshell.shell_common import Session


def text_of(renderable: Any, width: int = 100) -> str:
    console = Console(
        width=width, record=True, color_system=None, file=io.StringIO()
    )
    console.print(renderable)
    return console.export_text()


@unittest.skipUnless(HAVE_RICH, "rich not installed")
class ReportViewTests(unittest.TestCase):
    def _failing(self) -> Report:
        report = Report("py_inter", "inter")
        report.total, report.passed = 3, 1
        report.failures = [
            Failure(["", "abc"], "", "'x'"),
            Failure(["a\tb", "b"], "b", "'a'"),
        ]
        return report

    def test_failures_show_call_edge_case_and_values(self) -> None:
        out = text_of(render.report_view(self._failing(), "inter"))
        self.assertIn("FAILED", out)
        self.assertIn("1/3 tests", out)
        self.assertIn("inter('', 'abc')", out)
        self.assertIn("edge case: empty string", out)
        self.assertIn("edge case: tabs", out)

    def test_blind_hides_inputs(self) -> None:
        out = text_of(render.report_view(self._failing(), "inter", blind=True))
        self.assertIn("2 failing tests, inputs hidden", out)
        self.assertNotIn("inter('', 'abc')", out)

    def test_fatal(self) -> None:
        report = Report("x", "f").fail(
            "FILE_MISSING", "expected your solution at r/x.py"
        )
        out = text_of(render.report_view(report, "f"))
        self.assertIn("File not found", out)
        self.assertIn("expected your solution at r/x.py", out)

    def test_passed(self) -> None:
        report = Report("x", "f")
        report.total = report.passed = 5
        self.assertIn("PASSED", text_of(render.report_view(report, "f")))

    def test_compact_is_one_line_per_failure(self) -> None:
        report = self._failing()
        report.failures *= 3  # 6 failures
        out = text_of(render.compact_report_view(report, "inter", hint="h"))
        lines = out.strip().splitlines()
        self.assertTrue(lines[0].startswith("✖ FAILED  1/3"))
        self.assertIn("inter('', 'abc')  (empty string)  got 'x' ≠ ''", out)
        self.assertEqual(sum("✖ inter(" in line for line in lines), 3)
        self.assertIn("… 3 more · d for details", out)
        self.assertEqual(lines[-1], "hint: h")

    def test_exam_trace_shows_only_the_first_failure(self) -> None:
        out = text_of(render.exam_trace_view(self._failing(), "inter"))
        self.assertTrue(out.startswith("FAILURE"))
        self.assertIn("inter('', 'abc')", out)
        self.assertNotIn("inter('a\\tb', 'b')", out)
        self.assertNotIn("edge case", out)  # no hints in the exam
        blind = text_of(
            render.exam_trace_view(self._failing(), "inter", blind=True)
        )
        self.assertEqual(blind.strip(), "FAILURE")
        report = Report("x", "f")
        report.total = report.passed = 5
        self.assertEqual(
            text_of(render.exam_trace_view(report, "f")).strip(), "SUCCESS"
        )


@unittest.skipUnless(HAVE_RICH, "rich not installed")
class ChartTests(unittest.TestCase):
    def test_sparkline_scales_to_the_maximum(self) -> None:
        self.assertEqual(render.sparkline([0, 4, 8]).plain, "▁▅█")
        self.assertEqual(render.sparkline([0, 0]).plain, "▁▁")

    def test_bar_width(self) -> None:
        self.assertEqual(len(render.bar(1, 4, 20).plain), 20)
        self.assertEqual(len(render.bar(0, 0, 8).plain), 8)

    def test_readiness_view_lists_every_exercise(self) -> None:
        levels = [
            (
                1,
                1,
                2,
                [("a", {"status": "passed"}), ("b", {"status": "untried"})],
            ),
            (2, 0, 1, [("c", {"status": "failed"})]),
        ]
        out = text_of(render.readiness_view(levels))
        for piece in (
            "Overall",
            "1/3",
            "Level 1",
            "Level 2",
            "a",
            "b",
            "c",
            "tried, never passed",
        ):
            self.assertIn(piece, out)

    def test_attempt_summary_counts_this_exercise_only(self) -> None:
        bad, ok, other = Report("a", "a"), Report("a", "a"), Report("b", "b")
        bad.total, bad.passed = 2, 1
        ok.total = ok.passed = 2
        self.assertEqual(render.attempt_summary([], "a"), "")
        entries = [
            ("10:00:00", "a", bad),
            ("10:01:00", "b", other),
        ]
        self.assertEqual(
            render.attempt_summary(entries, "a"),
            "graded 1× · last 10:00:00 ✖ 1/2",
        )
        entries.append(("10:02:00", "a", ok))
        self.assertEqual(
            render.attempt_summary(entries, "a"), "graded 2× · last 10:02:00 ✔"
        )

    def test_attempt_summary_without_score_hides_the_count(self) -> None:
        bad = Report("a", "a")
        bad.total, bad.passed = 17, 5
        self.assertEqual(
            render.attempt_summary([("14:02:11", "a", bad)], "a", score=False),
            "graded 1× · last 14:02:11 ✖",
        )

    def test_per_exercise_worst_first(self) -> None:
        summary = {
            "per_exercise": {
                "good": {"passes": 2, "attempts": 2},
                "bad": {"passes": 0, "attempts": 3},
            }
        }
        out = text_of(render.per_exercise_view(summary))
        self.assertLess(out.index("bad"), out.index("good"))
        empty = render.per_exercise_view({"per_exercise": {}})
        self.assertIn("no grading history", text_of(empty))

    def test_progress_marks_guide_read(self) -> None:
        summary = {
            "per_exercise": {
                "py_a": {"passes": 1, "attempts": 2},
                "py_b": {"passes": 1, "attempts": 2},
                "py_c": {"passes": 1, "attempts": 2},
            }
        }
        with mock.patch.object(
            guides, "has_guide", lambda name: name != "py_c"
        ):
            out = text_of(
                render.per_exercise_view(summary, ["py_a", "py_c"])
            )
        lines = {ln.split()[0]: ln for ln in out.splitlines() if ln.strip()}
        self.assertIn("guide read", lines["py_a"])
        self.assertNotIn("guide read", lines["py_b"])  # not read
        self.assertNotIn("guide read", lines["py_c"])  # no guide exists

    def test_stepper(self) -> None:
        class S(object):
            level = 2

        session = cast(Session, S())  # stepper() only reads .level
        self.assertEqual(render.stepper(session, 4).plain, "● ◉ ○ ○ ")


@unittest.skipUnless(HAVE_RICH, "rich not installed")
class GuideStepViewTests(unittest.TestCase):
    GUIDE = (
        "## First\n? Which rule decides, `a < b`?\nLength decides first.\n"
        "\n```python\nx = (2, 9) < (3, 0)\n```\n\n**n * n** steps\n"
        "see: tuple-comparison\n\n"
        "## Second\n? Smaller?\npredict: (3, 'b') < (3, 'a') = False\n"
        "Tie on 3, then 'b' > 'a'.\n"
    )

    def _guide(self) -> guides.Guide:
        return guides.parse_guide("py_x", self.GUIDE)

    def test_step_hides_body_until_revealed(self) -> None:
        hidden = text_of(render.guide_step_view(self._guide(), 0, False,
                                                None))
        self.assertIn("step 1 of 2", hidden)
        self.assertIn("First", hidden)
        self.assertIn("Which rule decides, a < b?", hidden)
        self.assertNotIn("Length decides first.", hidden)
        self.assertNotIn("tuple-comparison", hidden)
        shown = text_of(render.guide_step_view(self._guide(), 0, True,
                                               None))
        self.assertIn("Length decides first.", shown)
        # Markdown: a code block without its fence, bold without stars
        self.assertIn("x = (2, 9) < (3, 0)", shown)
        self.assertNotIn("```", shown)
        self.assertIn("n * n steps", shown)
        self.assertNotIn("**", shown)
        self.assertIn("tuple-comparison", shown)

    def test_inline_code_has_no_background(self) -> None:
        # the terminal's own colours: no black box behind `name`, also
        # once Copyable has flattened the Markdown to Text
        console = Console(width=60, file=io.StringIO())
        flat = render.to_text(render.markdown(["use `xs` here"]), 60,
                              console)
        spans = [s for s in flat.spans
                 if flat.plain[s.start:s.end] == "xs"]
        self.assertTrue(spans)
        for span in spans:
            style = console.get_style(span.style)
            self.assertIsNone(style.bgcolor)
            self.assertTrue(style.bold)
        # the console's own theme is left as it was
        self.assertIsNotNone(console.get_style("markdown.code").bgcolor)

    def test_predict_shows_verdict(self) -> None:
        guide = self._guide()
        asked = text_of(render.guide_step_view(guide, 1, False, None))
        self.assertIn("(3, 'b') < (3, 'a')", asked)
        self.assertNotIn("False", asked)
        right = text_of(render.guide_step_view(guide, 1, True, " false "))
        self.assertIn("✔", right)
        self.assertIn("False", right)
        wrong = text_of(render.guide_step_view(guide, 1, True, "True"))
        self.assertIn("✖", wrong)
        self.assertIn("True", wrong)
        self.assertIn("expected False", wrong)
        # cancelled: revealed without a verdict, the expected value shown
        skipped = text_of(render.guide_step_view(guide, 1, True, None))
        self.assertNotIn("✔", skipped)
        self.assertNotIn("✖", skipped)
        self.assertIn("False", skipped)
