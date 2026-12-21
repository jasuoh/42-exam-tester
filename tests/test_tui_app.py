#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The full-screen app (examshell/tui/app.py), driven headless through
Textual's test pilot. Skipped where Textual isn't installed (it's optional)."""

from __future__ import annotations

import argparse
import contextlib
import os
import sys
import tempfile
import threading
import unittest
from typing import Any, Dict, List, Optional, TYPE_CHECKING
from unittest import mock

from examshell import examshell as py_shell
from examshell import (
    guides,
    layout,
    session_store,
    settings,
    shell_common,
    stats,
    subject_lang,
    tui,
    ui,
)
from examshell.grader import Report
from examshell.tui import clipboard
from tests import chdir_temp, write_solution

HAVE_TEXTUAL = tui.available()
if HAVE_TEXTUAL:
    from textual import events
    from textual.app import App
    from textual.coordinate import Coordinate
    from textual.widgets import DataTable, OptionList

    from examshell.tui import app as tui_app

GOOD_INTER = (
    "def inter(s1, s2):\n    out = ''\n    for c in s1:\n"
    "        if c in s2 and c not in out:\n"
    "            out += c\n    return out\n"
)


def _cfg(rendu: str, **overrides: Any) -> py_shell.Config:
    values = dict(
        rendu=rendu,
        timeout=3,
        fuzz=5,
        strict_imports=False,
        strict=False,
        show_fails=4,
        diff=False,
        seed=1,
        relaxed=False,
        time_limit=None,
        no_update_check=True,
        blind=False,
    )
    values.update(overrides)
    return py_shell.Config(argparse.Namespace(**values))


# A mixin for TestCase subclasses: the type checker sees TestCase's
# addCleanup() through it, at runtime it stays a plain object.
if TYPE_CHECKING:
    _Base = unittest.TestCase
else:
    _Base = object


class _Isolated(_Base):
    """Every file the app writes goes to a throwaway directory."""

    def isolate(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.rendu = os.path.join(tmp.name, "rendu")
        os.makedirs(self.rendu)
        chdir_temp(self)  # switching exams opens the default c_rendu/
        for module, name, value in (
            (stats, "STATS_PATH", os.path.join(tmp.name, "stats.jsonl")),
            (stats, "DATA_DIR", tmp.name),
            (session_store, "DATA_DIR", tmp.name),
            (settings, "DATA_DIR", tmp.name),
            (settings, "CONFIG_PATH", os.path.join(tmp.name, "config.json")),
        ):
            patcher = mock.patch.object(module, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        # and nothing reaches the real system clipboard
        no_clipboard = mock.patch.object(
            clipboard, "_tools", return_value=None
        )
        no_clipboard.start()
        self.addCleanup(no_clipboard.stop)


def _menu_ids(app: Any) -> List[Optional[str]]:
    menu = app.screen.query_one("#menu", OptionList)
    return [menu.get_option_at_index(i).id for i in range(menu.option_count)]


@unittest.skipUnless(HAVE_TEXTUAL, "Textual not installed (optional)")
class TuiAppTests(_Isolated, unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.isolate()

    async def test_menu_to_practice_and_grade(self) -> None:
        write_solution(self.rendu, "py_inter", GOOD_INTER)
        guides.mark_guide_declined("py_inter")  # no first-open offer
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        async with app.run_test(size=(120, 36)) as pilot:
            self.assertIsInstance(app.screen, tui_app.MenuScreen)
            await pilot.press("down", "down", "enter")  # Practice
            self.assertIsInstance(app.screen, tui_app.PickerScreen)
            await pilot.press("slash", *"py_inter", "enter", "enter")
            screen = app.screen
            assert isinstance(screen, tui_app.PracticeScreen)
            self.assertEqual(screen.ex_name, "py_inter")
            await pilot.press("g")
            await app.workers.wait_for_complete()
            await pilot.pause()
            self.assertEqual(
                app.screen.query_one("#results-pane").border_title, "grademe"
            )
            self.assertIn(
                "✔ PASSED",
                str(
                    app.screen.query_one("#results", tui_app.Copyable).render()
                ),
            )
            self.assertEqual(len(screen.log_entries), 1)
            self.assertIn(
                "graded 1×",
                str(app.screen.query_one("#results-pane").border_subtitle),
            )
        self.assertEqual(
            stats.exercise_status("py", ["py_inter"])["py_inter"]["status"],
            "passed",
        )

    async def test_start_practice_opens_picker(self) -> None:
        app = tui_app.ExamShellApp(
            py_shell, _cfg(self.rendu), start="practice"
        )
        async with app.run_test(size=(120, 36)) as pilot:
            self.assertIsInstance(app.screen, tui_app.PickerScreen)
            await pilot.press("escape")
            self.assertIsInstance(app.screen, tui_app.MenuScreen)

    async def test_side_panels_hide_on_narrow_terminals(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        async with app.run_test(size=(140, 36)) as pilot:
            self.assertTrue(app.screen.query_one("#menu-right").display)
            await pilot.resize_terminal(80, 24)
            await pilot.pause()
            self.assertFalse(app.screen.query_one("#menu-right").display)

    async def test_exam_login_refused_new_and_quit_to_summary(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu), start="exam")
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            self.assertIsInstance(app.screen, tui_app.PromptModal)
            await pilot.press(*"alice", "enter")
            exam = app.screen
            assert isinstance(exam, tui_app.ExamScreen)
            first = exam.run.current_ex
            await pilot.press("n")  # not in realistic mode
            self.assertEqual(exam.run.current_ex, first)
            await pilot.press("g")
            await app.workers.wait_for_complete()
            await pilot.pause()
            self.assertEqual(exam.run.session.attempts, 1)
            # like the real grademe: FAILURE, no passed/total score
            subtitle = str(exam.query_one("#results-pane").border_subtitle)
            self.assertIn("graded 1×", subtitle)
            self.assertTrue(subtitle.endswith(" ✖"), subtitle)
            await pilot.press("escape", "y")
            await pilot.pause()
            summary = app.screen
            assert isinstance(summary, tui_app.SummaryScreen)
            self.assertFalse(summary.result.passed)
        saved = session_store.load("py")
        assert saved is not None
        self.assertEqual(
            (saved["login"], saved["current_ex"]), ("alice", first)
        )

    async def test_tui_exam_start_shows_checklist(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu), start="exam")
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            await pilot.press(*"alice", "enter")
            await pilot.pause()
            text = " ".join(str(n.message) for n in app._notifications)
            self.assertIn("push the whole folder", text)
            exam = app.screen
            assert isinstance(exam, tui_app.ExamScreen)
            ex = exam.run.ensure_exercise()
            self.assertIn(os.path.join(self.rendu, ex, ex + ".py"), text)

    async def test_leaving_without_esc_saves_the_exam(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu), start="exam")
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.press(*"alice", "enter")
            exam = app.screen
            assert isinstance(exam, tui_app.ExamScreen)
            first = exam.run.current_ex
            await pilot.press("g")
            await app.workers.wait_for_complete()
            await pilot.pause()
        # the pilot exits like ctrl+q: no esc → y, yet the run is saved
        saved = session_store.load("py")
        assert saved is not None
        self.assertEqual(
            (saved["login"], saved["current_ex"], saved["attempts"]),
            ("alice", first, 1),
        )

    async def test_esc_on_resume_and_login_goes_back_to_the_menu(
        self,
    ) -> None:
        run = shell_common.ExamRun(py_shell, _cfg(self.rendu))
        run.start("alice")
        run.ensure_exercise()
        run.save()
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu), start="exam")
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            self.assertIsInstance(app.screen, tui_app.ConfirmModal)
            await pilot.press("escape")
            await pilot.pause()
            self.assertIsInstance(app.screen, tui_app.MenuScreen)
        self.assertIsNotNone(session_store.load("py"))  # kept

        session_store.clear("py")
        solution = write_solution(self.rendu, "py_inter", GOOD_INTER)
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu), start="exam")
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            self.assertIsInstance(app.screen, tui_app.PromptModal)
            await pilot.press("escape")
            await pilot.pause()
            self.assertIsInstance(app.screen, tui_app.MenuScreen)
        self.assertTrue(os.path.isfile(solution))  # nothing archived
        self.assertIsNone(session_store.load("py"))  # nothing started

    async def test_passing_every_level_ends_on_a_passed_summary(self) -> None:
        report = Report("x", "f")
        report.total = report.passed = 3

        def always_pass(
            sh: object,
            ex_name: str,
            rng: object,
            cfg: object,
            mode: str = "practice",
        ) -> shell_common.GradeOutcome:
            return shell_common.GradeOutcome(report, "unused")

        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu), start="exam")
        with mock.patch.object(shell_common, "grade", side_effect=always_pass):
            async with app.run_test(size=(120, 36)) as pilot:
                await pilot.press("enter")  # default login
                for _ in range(py_shell.N_LEVELS):
                    await pilot.press("g")
                    await app.workers.wait_for_complete()
                    await pilot.pause()
                summary = app.screen
                assert isinstance(summary, tui_app.SummaryScreen)
                self.assertTrue(summary.result.passed)
        self.assertIsNone(session_store.load("py"))
        self.assertEqual(len(stats.exam_history("py")), 1)

    async def test_exam_ending_under_a_dialog_reaches_the_summary(
        self,
    ) -> None:
        report = Report("x", "f")
        report.total = report.passed = 3
        release = threading.Event()

        def slow_pass(
            *args: object, **kwargs: object
        ) -> shell_common.GradeOutcome:
            release.wait(5)
            return shell_common.GradeOutcome(report, "unused")

        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu), start="exam")
        with mock.patch.object(shell_common, "grade", side_effect=slow_pass):
            async with app.run_test(size=(120, 36)) as pilot:
                await pilot.press(*"alice", "enter")
                exam = app.screen
                assert isinstance(exam, tui_app.ExamScreen)
                exam.run.session.level = py_shell.N_LEVELS  # the last one
                await pilot.press("g", "escape")  # quit? open on the pass
                self.assertIsInstance(app.screen, tui_app.ConfirmModal)
                release.set()
                await app.workers.wait_for_complete()
                await pilot.pause()
                self.assertIsInstance(app.screen, tui_app.SummaryScreen)
                self.assertNotIn(exam, app.screen_stack)

        app = tui_app.ExamShellApp(
            py_shell, _cfg(self.rendu, time_limit=1), start="exam"
        )
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.press(*"bob", "enter")
            exam = app.screen
            assert isinstance(exam, tui_app.ExamScreen)
            await pilot.press("question_mark")  # help open when time is up
            self.assertIsInstance(app.screen, tui_app.HelpModal)
            start = exam.run.session.start_time
            assert start is not None
            exam.run.session.start_time = start - 120
            exam.tick()
            await pilot.pause()
            summary = app.screen
            assert isinstance(summary, tui_app.SummaryScreen)
            self.assertNotIn(exam, app.screen_stack)
            await pilot.press("escape")
            await pilot.pause()
            self.assertIsInstance(app.screen, tui_app.MenuScreen)

    async def test_leaving_practice_while_grading_is_safe(self) -> None:
        report = Report("py_inter", "inter")
        report.total, report.passed = 3, 1
        release = threading.Event()

        def slow_grade(
            *args: object, **kwargs: object
        ) -> shell_common.GradeOutcome:
            release.wait(5)
            return shell_common.GradeOutcome(report, "unused")

        app = tui_app.ExamShellApp(
            py_shell, _cfg(self.rendu), start=("practice", "py_inter")
        )
        with mock.patch.object(shell_common, "grade", side_effect=slow_grade):
            async with app.run_test(size=(120, 36)) as pilot:
                await pilot.pause()
                practice = app.screen
                assert isinstance(practice, tui_app.PracticeScreen)
                await pilot.press("g", "escape")
                self.assertIsInstance(app.screen, tui_app.MenuScreen)
                release.set()
                await app.workers.wait_for_complete()
                await pilot.pause()
                self.assertIsInstance(app.screen, tui_app.MenuScreen)
                # the result for the screen we left is dropped, not
                # half-applied to it
                self.assertEqual(practice.log_entries, [])
                self.assertIsNone(practice.outcome)

    async def test_redraw_is_ignored_while_grading(self) -> None:
        app = tui_app.ExamShellApp(
            py_shell, _cfg(self.rendu, relaxed=True), start="exam"
        )
        async with app.run_test(size=(140, 36)) as pilot:
            await pilot.press(*"bob", "enter")
            exam = app.screen
            assert isinstance(exam, tui_app.ExamScreen)
            first = exam.run.current_ex
            exam.grading = True  # a grade still running in its worker
            await pilot.press("n")
            self.assertEqual(exam.run.current_ex, first)

    async def test_picker_preview_follows_the_cursor(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        async with app.run_test(size=(140, 36)) as pilot:
            await pilot.press("down", "down", "enter")  # Practice
            picker = app.screen
            await pilot.press("down", "down")
            await pilot.pause()
            table: DataTable[str] = picker.query_one("#table", DataTable)
            name = table.coordinate_to_cell_key(Coordinate(2, 0)).row_key.value
            self.assertEqual(
                picker.query_one("#preview-pane").border_title, name
            )
            await pilot.press("enter")  # open it, come back
            await pilot.press("escape")
            await pilot.pause()
            self.assertEqual(table.cursor_row, 2)
            await pilot.press("slash", *"zzqqxx")  # no match clears it
            await pilot.pause()
            self.assertIsNone(picker.query_one("#preview-pane").border_title)

    async def test_d_toggles_the_full_details(self) -> None:
        from examshell.grader import Failure

        report = Report("py_inter", "inter")
        report.total, report.passed = 9, 0
        report.failures = [
            Failure(["a%d" % i, "b"], "", "'x'") for i in range(9)
        ]
        outcome = shell_common.GradeOutcome(report, "unused")
        app = tui_app.ExamShellApp(
            py_shell, _cfg(self.rendu), start=("practice", "py_inter")
        )
        with mock.patch.object(shell_common, "grade", return_value=outcome):
            async with app.run_test(size=(100, 40)) as pilot:
                await pilot.pause()
                await pilot.press("g")
                await app.workers.wait_for_complete()
                await pilot.pause()
                results = app.screen.query_one("#results", tui_app.Copyable)
                self.assertIn("6 more", str(results.render()))
                await pilot.press("d")
                await pilot.pause()
                full = str(results.render())
                self.assertIn("expected", full)
                self.assertIn("inter('a8', 'b')", full)
                await pilot.press("d")
                await pilot.pause()
                self.assertIn("6 more", str(results.render()))

    async def test_e_opens_the_solution_in_vs_code(self) -> None:
        app = tui_app.ExamShellApp(
            py_shell, _cfg(self.rendu), start=("practice", "py_inter")
        )
        path = layout.exercise_path(self.rendu, "py_inter", ".py")
        with mock.patch(
            "shutil.which", return_value="/usr/bin/code"
        ), mock.patch("subprocess.Popen") as popen:
            async with app.run_test(size=(100, 36)) as pilot:
                await pilot.pause()
                await pilot.press("e")
                await pilot.pause()
        self.assertTrue(os.path.isfile(path))  # a stub first
        self.assertEqual(popen.call_args[0][0], ["code", path])

    async def _press_e_with_editor(self, editor: str) -> None:
        """Press `e` with no `code` and $EDITOR = `editor`, which can't be
        started: the app must stay up and say why."""
        app = tui_app.ExamShellApp(
            py_shell, _cfg(self.rendu), start=("practice", "py_inter")
        )
        with mock.patch("shutil.which", return_value=None), mock.patch.dict(
            os.environ, {"VISUAL": "", "EDITOR": editor}
        ), mock.patch.object(
            app, "suspend", return_value=contextlib.nullcontext()
        ):
            async with app.run_test(size=(100, 36)) as pilot:
                await pilot.pause()
                await pilot.press("e")
                await pilot.pause()
                self.assertIsInstance(app.screen, tui_app.PracticeScreen)
                self.assertTrue(
                    any("editor" in str(n.message) for n in app._notifications)
                )

    async def test_e_survives_an_editor_that_is_not_installed(self) -> None:
        # $EDITOR set to something missing used to raise FileNotFoundError
        # out of the action — the whole app (and the exam) went down.
        await self._press_e_with_editor("examshell-no-such-editor")

    async def test_e_survives_an_editor_with_bad_quoting(self) -> None:
        await self._press_e_with_editor("vim '")  # shlex: no closing quote

    def test_editor_falls_back_to_editor_env(self) -> None:
        with mock.patch("shutil.which", return_value=None):
            with mock.patch.dict(
                os.environ, {"VISUAL": "", "EDITOR": "vim -p"}
            ):
                self.assertEqual(
                    tui_app.editor_command("x.py"), ["vim", "-p", "x.py"]
                )
            with mock.patch.dict(os.environ, {"VISUAL": "", "EDITOR": ""}):
                self.assertIsNone(tui_app.editor_command("x.py"))

    async def test_drill_keeps_its_session_log_across_exercises(self) -> None:
        report = Report("x", "f")
        report.total = report.passed = 1
        outcome = shell_common.GradeOutcome(report, "unused")
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        with mock.patch.object(shell_common, "grade", return_value=outcome):
            async with app.run_test(size=(140, 36)) as pilot:
                app.push_screen(
                    tui_app.PracticeScreen(
                        "py_inter",
                        mode="drill",
                        queue=["py_inter", "py_inter"],
                    )
                )
                await pilot.pause()
                await pilot.press("g")
                await app.workers.wait_for_complete()
                await pilot.pause()
                await pilot.press("n")
                await pilot.pause()
                screen = app.screen
                assert isinstance(screen, tui_app.PracticeScreen)
                self.assertEqual(screen.position, 1)
                self.assertEqual(len(screen.log_entries), 1)

    async def test_subject_and_results_can_be_copied(self) -> None:
        write_solution(self.rendu, "py_inter", GOOD_INTER)
        app = tui_app.ExamShellApp(
            py_shell, _cfg(self.rendu), start=("practice", "py_inter")
        )
        async with app.run_test(size=(140, 36)) as pilot:
            await pilot.pause()
            for wid, piece in (
                ("#subject", "Assignment name"),
                ("#results", "press g to grade"),
            ):
                app.screen.query_one(wid).text_select_all()
                await pilot.pause()
                copied = app.screen.get_selected_text() or ""
                self.assertIn(piece, copied)
                self.assertFalse(
                    any(line != line.rstrip() for line in copied.split("\n"))
                )
                app.screen.clear_selection()

    async def test_learn_is_first_menu_entry(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        async with app.run_test(size=(120, 36)):
            self.assertEqual(
                _menu_ids(app),
                ["learn", "exam", "practice", "progress", "switch", "quit"],
            )

    async def test_no_learn_entry_for_c(self) -> None:
        from c_exam import examshell as c_shell

        self.addCleanup(py_shell.use_rank, "03")
        five = ["exam", "practice", "progress", "switch", "quit"]
        app = tui_app.ExamShellApp(
            c_shell, c_shell.default_config(no_update_check=True)
        )
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            self.assertEqual(_menu_ids(app), five)
            app.switch_exam("py05")  # no guides for Rank 05 either
            await pilot.pause()
            self.assertEqual(_menu_ids(app), five)
            app.switch_exam("py04")
            await pilot.pause()
            self.assertEqual(_menu_ids(app)[0], "learn")

    async def test_progress_screen_leads_to_the_gaps(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        async with app.run_test(size=(120, 36)) as pilot:
            app.push_screen(tui_app.ProgressScreen())
            await pilot.pause()
            self.assertIsInstance(app.screen, tui_app.ProgressScreen)
            await pilot.press("p")
            await pilot.pause()
            picker = app.screen
            assert isinstance(picker, tui_app.PickerScreen)
            self.assertEqual(picker.pool, "gaps")
            # nothing tried yet: the gaps are the first exam exercises,
            # and picking one starts a drill through all of them — the
            # first one has a guide, offered once, here declined
            await pilot.press("enter")
            await pilot.pause()
            self.assertIsInstance(app.screen, tui_app.ConfirmModal)
            await pilot.press("n")
            await pilot.pause()
            drill = app.screen
            assert isinstance(drill, tui_app.PracticeScreen)
            self.assertEqual(drill.mode, "drill")
            self.assertEqual(len(drill.queue or []), shell_common.DRILL_SIZE)

    async def test_picker_tabs_switch_the_pool(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        async with app.run_test(size=(120, 36)) as pilot:
            app.push_screen(tui_app.PickerScreen())
            await pilot.pause()
            picker = app.screen
            assert isinstance(picker, tui_app.PickerScreen)
            exam_names = {e[2] for e in picker.entries}
            # only what the exam can draw
            self.assertEqual(
                exam_names,
                {
                    n
                    for pool in py_shell.STANDARD_LEVELS.values()
                    for n in pool
                },
            )
            await pilot.press("tab", "tab")  # exam → gaps → extra
            await pilot.pause()
            self.assertEqual(picker.pool, "extra")
            extra_names = {e[2] for e in picker.entries}
            self.assertTrue(extra_names)
            self.assertFalse(exam_names & extra_names)
            table: DataTable[str] = picker.query_one("#table", DataTable)
            table.move_cursor(row=table.row_count - 1)  # a training one
            await pilot.press("enter")
            await pilot.pause()
            practice = app.screen
            assert isinstance(practice, tui_app.PracticeScreen)
            self.assertEqual(practice.mode, "train")


@unittest.skipUnless(HAVE_TEXTUAL, "Textual not installed (optional)")
class TuiGuideTests(_Isolated, unittest.IsolatedAsyncioTestCase):
    """GuideScreen: the question first, the rest on space."""

    def setUp(self) -> None:
        self.isolate()

    def _messages(self, app: Any) -> str:
        return " ".join(str(n.message) for n in app._notifications)

    async def test_space_walks_through_the_guide(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        async with app.run_test(size=(120, 40)) as pilot:
            tui_app.open_guide(app, "py_cryptic_sorter")
            await pilot.pause()
            screen = app.screen
            assert isinstance(screen, tui_app.GuideScreen)
            n = len(screen.guide.steps)
            self.assertEqual((screen.index, screen.revealed[0]), (0, False))
            await pilot.press("space")  # step 1: reveal
            self.assertTrue(screen.revealed[0])
            await pilot.press("space")  # step 2, a predict step
            self.assertEqual(screen.index, 1)
            await pilot.press("space")
            self.assertIsInstance(app.screen, tui_app.PromptModal)
            await pilot.press(*"false", "enter")
            self.assertIs(app.screen, screen)
            self.assertEqual(screen.answers[1], "false")
            self.assertTrue(screen.revealed[1])
            await pilot.press("space", "space")  # step 3, its predict
            self.assertIsInstance(app.screen, tui_app.PromptModal)
            await pilot.press("escape")  # no answer: revealed anyway
            self.assertIs(app.screen, screen)
            self.assertTrue(screen.revealed[2])
            self.assertIsNone(screen.answers[2])
            await pilot.press("b")
            self.assertEqual(screen.index, 1)
            while screen.index < n - 1 or not screen.revealed[n - 1]:
                await pilot.press("space")
                self.assertIs(app.screen, screen)
            await pilot.press("space")  # past the last step: stays
            self.assertEqual(screen.index, n - 1)
            await pilot.press("escape")
            await pilot.pause()
            practice = app.screen
            assert isinstance(practice, tui_app.PracticeScreen)
            self.assertEqual(
                (practice.ex_name, practice.mode),
                ("py_cryptic_sorter", "learn"),
            )

    async def test_concept_opens_and_closes(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        async with app.run_test(size=(120, 40)) as pilot:
            tui_app.open_guide(app, "py_cryptic_sorter")
            await pilot.pause()
            screen = app.screen
            assert isinstance(screen, tui_app.GuideScreen)
            await pilot.press("c")  # step 1 has no see:
            self.assertIs(app.screen, screen)
            self.assertIn("no concept page for this step",
                          self._messages(app))
            await pilot.press("space", "space")  # step 2: tuple-comparison
            await pilot.press("c")
            modal = app.screen
            assert isinstance(modal, tui_app.ConceptModal)
            self.assertEqual(modal.concept.name, "tuple-comparison")
            await pilot.press("escape")
            self.assertIs(app.screen, screen)
            # the last step names two pages: a chooser, then the page
            screen.index = len(screen.guide.steps) - 1
            self.assertGreater(len(screen.guide.steps[-1].see), 1)
            with mock.patch.object(
                guides, "load_concept", wraps=guides.load_concept
            ) as load:
                await pilot.press("c")
                self.assertIsInstance(app.screen, tui_app.ChoiceModal)
                await pilot.press("enter")
                await pilot.pause()
            # read once each for the chooser, not again on the pick
            self.assertEqual(load.call_count, len(screen.guide.steps[-1].see))
            modal = app.screen
            assert isinstance(modal, tui_app.ConceptModal)
            self.assertEqual(modal.concept.name, screen.guide.steps[-1].see[0])
            await pilot.press("escape")
            self.assertIs(app.screen, screen)

    async def test_a_blank_answer_reveals_without_a_verdict(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        async with app.run_test(size=(120, 40)) as pilot:
            tui_app.open_guide(app, "py_cryptic_sorter")
            await pilot.pause()
            screen = app.screen
            assert isinstance(screen, tui_app.GuideScreen)
            await pilot.press("space", "space", "space")  # step 2 predict
            self.assertIsInstance(app.screen, tui_app.PromptModal)
            await pilot.press("space", "space", "enter")
            self.assertIs(app.screen, screen)
            self.assertTrue(screen.revealed[1])
            self.assertIsNone(screen.answers[1])

    async def test_concept_fits_80_columns(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        async with app.run_test(size=(80, 40)) as pilot:
            tui_app.open_guide(app, "py_cryptic_sorter")
            await pilot.pause()
            await pilot.press("space", "space", "c")  # tuple-comparison
            await pilot.pause()
            modal = app.screen
            assert isinstance(modal, tui_app.ConceptModal)
            box = modal.query_one("#concept").region
            self.assertGreaterEqual(box.x, 0)
            self.assertLessEqual(box.right, 80)
            # the Markdown is rendered: a code block, no fence markers
            body = str(modal.query_one(tui_app.Copyable).render())
            self.assertIn('("b", 1) < ("a", 9)', body)
            self.assertNotIn("```", body)
            self.assertNotIn("`<`", body)
            for line in body.splitlines():
                self.assertLessEqual(len(line.rstrip()), 80, line)

    async def test_broken_guide_falls_back(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        broken = guides.GuideError("py_cryptic_sorter.md:3: oops")
        async with app.run_test(size=(120, 40)) as pilot:
            with mock.patch.object(guides, "load_guide", side_effect=broken):
                tui_app.open_guide(app, "py_cryptic_sorter")
            await pilot.pause()
            screen = app.screen
            assert isinstance(screen, tui_app.PracticeScreen)
            self.assertEqual(screen.mode, "learn")
            self.assertIn("py_cryptic_sorter.md:3", self._messages(app))
            # no guide at all: the same fallback
            await pilot.press("escape")
            with mock.patch.object(guides, "load_guide", return_value=None):
                tui_app.open_guide(app, "py_cryptic_sorter")
            await pilot.pause()
            self.assertIsInstance(app.screen, tui_app.PracticeScreen)
            self.assertIn("no guide", self._messages(app))


@unittest.skipUnless(HAVE_TEXTUAL, "Textual not installed (optional)")
class TuiLearnTests(_Isolated, unittest.IsolatedAsyncioTestCase):
    """Learn in the menu, the offer on first open, `l` in Practice."""

    def setUp(self) -> None:
        self.isolate()

    def _messages(self, app: Any) -> str:
        return " ".join(str(n.message) for n in app._notifications)

    async def _pick(self, app: Any, pilot: Any, name: str) -> None:
        """Practice → the exam pool → `name` → enter."""
        app.push_screen(tui_app.PickerScreen())
        await pilot.pause()
        await pilot.press("slash", *name, "enter", "enter")
        await pilot.pause()

    async def test_learn_lists_only_guided_exercises(self) -> None:
        guided = sorted(
            n
            for n in guides.IN_SCOPE & set(py_shell.ALL_EXERCISES)
            if guides.has_guide(n)
        )
        self.assertTrue(guided)
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.press("enter")  # Learn, highlighted first
            await pilot.pause()
            learn = app.screen
            assert isinstance(learn, tui_app.LearnScreen)
            self.assertEqual(sorted(e[2] for e in learn.entries), guided)
            levels = [e[1] for e in learn.entries]
            self.assertEqual(levels, sorted(levels))  # level order
            table: DataTable[str] = learn.query_one("#table", DataTable)
            self.assertNotIn("guide read", str(table.get_row_at(0)))
            first = learn.entries[0][2]  # the top row: lowest level
            await pilot.press("enter")
            await pilot.pause()
            self.assertIsInstance(app.screen, tui_app.GuideScreen)
            self.assertTrue(guides.seen_guide(first))
            await pilot.press("escape")  # → practice, in learn mode
            await pilot.pause()
            practice = app.screen
            assert isinstance(practice, tui_app.PracticeScreen)
            self.assertEqual(practice.mode, "learn")
            await pilot.press("escape")
            await pilot.pause()
            self.assertIs(app.screen, learn)
            self.assertIn("guide read", str(table.get_row_at(0)))

    async def test_offer_is_asked_once(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        async with app.run_test(size=(120, 36)) as pilot:
            await self._pick(app, pilot, "py_cryptic_sorter")
            modal = app.screen
            assert isinstance(modal, tui_app.ConfirmModal)
            self.assertEqual(
                modal.question, "Walk through what this exercise wants first?"
            )
            await pilot.press("n")  # no: plain practice, and remembered
            await pilot.pause()
            practice = app.screen
            assert isinstance(practice, tui_app.PracticeScreen)
            self.assertEqual(practice.mode, "practice")
            self.assertFalse(guides.seen_guide("py_cryptic_sorter"))
            self.assertTrue(guides.offered("py_cryptic_sorter"))
            # Progress marks guides_seen only: a no leaves no "guide read"
            self.assertEqual(guides.seen_guides(), [])
            await pilot.press("escape")
            await pilot.pause()
            await pilot.press("enter")  # the same row again: no question
            await pilot.pause()
            self.assertIsInstance(app.screen, tui_app.PracticeScreen)
            # an exercise without a guide is never asked about
            await pilot.press("escape")
            app.pop_screen()
            await pilot.pause()
            with tempfile.TemporaryDirectory() as empty:
                with mock.patch.object(guides, "GUIDES_DIR", empty):
                    await self._pick(app, pilot, "py_inter")
            self.assertIsInstance(app.screen, tui_app.PracticeScreen)
        # yes, on a fresh device: the guide
        settings.save_config({})
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        async with app.run_test(size=(120, 36)) as pilot:
            await self._pick(app, pilot, "py_cryptic_sorter")
            await pilot.press("y")
            await pilot.pause()
            self.assertIsInstance(app.screen, tui_app.GuideScreen)
            self.assertTrue(guides.seen_guide("py_cryptic_sorter"))
            await pilot.press("escape")  # back to the practice it offered
            await pilot.pause()
            practice = app.screen
            assert isinstance(practice, tui_app.PracticeScreen)
            self.assertEqual(practice.mode, "practice")
            await pilot.press("escape")
            await pilot.pause()
            self.assertIsInstance(app.screen, tui_app.PickerScreen)

    async def test_yes_from_my_gaps_keeps_the_drill(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        async with app.run_test(size=(120, 36)) as pilot:
            app.push_screen(tui_app.PickerScreen("gaps"))
            await pilot.pause()
            await pilot.press("enter")  # the first gap has a guide
            await pilot.pause()
            self.assertIsInstance(app.screen, tui_app.ConfirmModal)
            await pilot.press("y")
            await pilot.pause()
            self.assertIsInstance(app.screen, tui_app.GuideScreen)
            await pilot.press("escape")
            await pilot.pause()
            drill = app.screen
            assert isinstance(drill, tui_app.PracticeScreen)
            self.assertEqual(drill.mode, "drill")
            self.assertEqual(len(drill.queue or []), shell_common.DRILL_SIZE)

    async def test_exam_never_offers_a_guide(self) -> None:
        # every exercise "has" a guide: whatever the exam draws
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        with mock.patch.object(guides, "has_guide", return_value=True):
            async with app.run_test(size=(120, 36)) as pilot:
                app.push_screen(tui_app.ExamScreen())
                await pilot.pause()
                await pilot.press(*"alice", "enter")
                await pilot.pause()
                exam = app.screen
                self.assertIsInstance(exam, tui_app.ExamScreen)
                await pilot.press("l")
                await pilot.pause()
                self.assertIs(app.screen, exam)
        self.assertNotIn("guides_seen", settings.load_config())

    async def test_l_reopens_the_guide(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        async with app.run_test(size=(120, 36)) as pilot:
            practice = tui_app.PracticeScreen("py_cryptic_sorter")
            app.push_screen(practice)
            await pilot.pause()
            await pilot.press("l")
            await pilot.pause()
            guide = app.screen
            assert isinstance(guide, tui_app.GuideScreen)
            self.assertEqual(guide.ex_name, "py_cryptic_sorter")
            await pilot.press("escape")  # back to the same practice
            await pilot.pause()
            self.assertIs(app.screen, practice)
            self.assertEqual(practice.mode, "practice")
            await pilot.press("escape")
            app.push_screen(tui_app.PracticeScreen("py_vowel_counter"))
            await pilot.pause()
            await pilot.press("l")
            await pilot.pause()
            self.assertIsInstance(app.screen, tui_app.PracticeScreen)
            self.assertIn(
                "no guide for this exercise yet", self._messages(app)
            )
        keys = [key for key, _text in tui_app.HelpModal.KEYS]
        for key in ("space", "b", "c", "l"):
            self.assertIn(key, keys)


@unittest.skipUnless(HAVE_TEXTUAL, "Textual not installed (optional)")
class TuiSwitchAndSyncTests(_Isolated, unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.isolate()

    async def _open_menu_item(
        self, app: tui_app.ExamShellApp, pilot: Any, item_id: str
    ) -> None:
        menu = app.screen.query_one("#menu", OptionList)
        index = [
            menu.get_option_at_index(i).id for i in range(menu.option_count)
        ].index(item_id)
        menu.highlighted = index
        await pilot.press("enter")
        await pilot.pause()

    async def test_switch_from_python_to_c_and_to_rank_05(self) -> None:
        from c_exam import examshell as c_shell

        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu, relaxed=True))
        async with app.run_test(size=(120, 36)) as pilot:
            await self._open_menu_item(app, pilot, "switch")
            self.assertIsInstance(app.screen, tui_app.ChoiceModal)
            app.screen.dismiss("c")
            await pilot.pause()
            self.assertIs(app.sh, c_shell)
            self.assertEqual(app.cfg.rendu, "c_rendu")
            self.assertTrue(app.cfg.relaxed)  # carried over
            self.assertIn("C · Exam Rank 02", app.label())
            self.assertEqual(settings.load_config()["tester"], "c")
            app.switch_exam("py05")
            self.assertIs(app.sh, py_shell)
            self.assertEqual(py_shell.RANK.id, "05")
            self.assertEqual(app.cfg.rendu, self.rendu)  # --rendu kept
            # remembered for the next `make`
            self.assertEqual(
                settings.load_config(), {"tester": "py", "rank": "05"}
            )
        py_shell.use_rank("03")

    async def test_switch_from_c_keeps_the_python_rendu(self) -> None:
        """`make RENDU=x` with C picked last: the app opens on C and x
        must still be Python's folder after a switch to Python."""
        from c_exam import examshell as c_shell

        app = tui_app.ExamShellApp(
            c_shell, c_shell.default_config(), rendus={"rendu": self.rendu}
        )
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            app.switch_exam("py04")
            self.assertEqual(app.cfg.rendu, self.rendu)
            app.switch_exam("c")
            self.assertEqual(app.cfg.rendu, "c_rendu")
        py_shell.use_rank("03")

    async def test_feedback_from_practice_prefills_the_exercise(self) -> None:
        from examshell import feedback

        app = tui_app.ExamShellApp(
            py_shell, _cfg(self.rendu), start=("practice", "py_inter")
        )
        with mock.patch.object(
            feedback, "open_in_browser", return_value=False
        ) as opened:
            async with app.run_test(size=(120, 36)) as pilot:
                await pilot.press("f")
                await pilot.pause()
        self.assertIn("exercise=py_inter", opened.call_args[0][0])

    async def test_sync_without_setup_warns_instead_of_failing(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        with mock.patch.object(App, "notify") as notify:
            async with app.run_test(size=(120, 36)) as pilot:
                await pilot.press("s")
                await pilot.pause()
        self.assertTrue(
            any("Settings (o)" in str(c) for c in notify.call_args_list)
        )

    async def test_sync_key_migrates_every_folder_first(self) -> None:
        """`s` on Python carries C's folder too: a flat C file there is
        moved into its folder before sync looks at it."""
        from examshell import sync

        c_rendu = os.path.join(os.path.dirname(self.rendu), "c_rendu")
        os.makedirs(c_rendu)
        with open(os.path.join(c_rendu, "ft_strlen.c"), "w") as fh:
            fh.write("mine")
        seen: List[bool] = []

        def fake_sync(*_args: Any, **_kwargs: Any) -> Any:
            seen.append(os.path.isfile(os.path.join(c_rendu, "ft_strlen.c")))
            raise sync.SyncError("offline")

        app = tui_app.ExamShellApp(
            py_shell, _cfg(self.rendu), rendus={"c_rendu": c_rendu}
        )
        with mock.patch.object(
            sync, "is_configured", return_value=True
        ), mock.patch.object(sync, "sync", side_effect=fake_sync):
            async with app.run_test(size=(120, 36)) as pilot:
                await pilot.press("s")
                await app.workers.wait_for_complete()
                await pilot.pause()
        self.assertEqual(seen, [False])
        self.assertTrue(
            os.path.isfile(os.path.join(c_rendu, "ft_strlen", "ft_strlen.c"))
        )

    async def test_new_solutions_folder_is_migrated(self) -> None:
        other = os.path.join(os.path.dirname(self.rendu), "other")
        os.makedirs(other)
        with open(os.path.join(other, "py_inter.py"), "w") as fh:
            fh.write("mine")
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        async with app.run_test(size=(120, 36)) as pilot:
            app.apply_rendu(other)
            await pilot.pause()
        self.assertTrue(
            os.path.isfile(os.path.join(other, "py_inter", "py_inter.py"))
        )


@unittest.skipUnless(HAVE_TEXTUAL, "Textual not installed (optional)")
class TuiSettingsTests(_Isolated, unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.isolate()
        config = mock.patch.object(
            settings, "CONFIG_PATH", os.path.join(self.rendu, "config.json")
        )
        config.start()
        self.addCleanup(config.stop)

    async def _change(
        self, app: Any, pilot: Any, key: str, text: Optional[str]
    ) -> None:
        menu = app.screen.query_one("#settings", OptionList)
        ids = [
            menu.get_option_at_index(i).id for i in range(menu.option_count)
        ]
        menu.highlighted = ids.index(key)
        await pilot.press("enter")
        await pilot.pause()
        if text is not None:
            await pilot.press(*text, "enter")
            await pilot.pause()

    async def test_settings_are_saved_and_applied(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        async with app.run_test(size=(100, 36)) as pilot:
            await pilot.press("o")
            await pilot.pause()
            self.assertIsInstance(app.screen, tui_app.SettingsScreen)
            await self._change(app, pilot, "time_limit", "90")
            await self._change(app, pilot, "timeout", "7")
            await self._change(app, pilot, "fuzz", "x")  # not a number
            await self._change(app, pilot, "auto_sync", None)  # a toggle
            self.assertEqual(app.cfg.time_limit, 90)
            self.assertEqual(app.cfg.timeout, 7)
            self.assertEqual(app.cfg.fuzz, 5)  # unchanged
            await self._change(app, pilot, "time_limit", "0")
            self.assertIsNone(app.cfg.time_limit)
        saved = settings.load_config()
        self.assertEqual(saved["timeout"], 7)
        self.assertTrue(saved["auto_sync"])
        self.assertNotIn("time_limit", saved)  # None isn't stored
        self.assertNotIn("fuzz", saved)
        # and a new session starts with them
        self.assertEqual(py_shell.default_config().timeout, 7)

    async def test_a_compiler_not_on_path_is_refused(self) -> None:
        from c_exam import examshell as c_shell

        cfg = c_shell.default_config(no_update_check=True)
        app = tui_app.ExamShellApp(c_shell, cfg)
        async with app.run_test(size=(100, 36)) as pilot:
            await pilot.press("o")
            await pilot.pause()
            await self._change(app, pilot, "cc", "clnag-not-there")
            self.assertEqual(cfg.cc, "cc")
        self.assertNotIn("cc", settings.load_config())


@unittest.skipUnless(HAVE_TEXTUAL, "Textual not installed (optional)")
class TuiFirstImpressionTests(_Isolated, unittest.IsolatedAsyncioTestCase):
    """The welcome question, `?` and the crash log."""

    def setUp(self) -> None:
        self.isolate()
        config = mock.patch.object(
            settings, "CONFIG_PATH", os.path.join(self.rendu, "config.json")
        )
        config.start()
        self.addCleanup(config.stop)
        self.addCleanup(py_shell.use_rank)

    async def test_the_first_start_asks_which_exam(self) -> None:
        from c_exam import examshell as c_shell

        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu), ask_exam=True)
        async with app.run_test(size=(100, 36)) as pilot:
            await pilot.pause()
            self.assertIsInstance(app.screen, tui_app.ChoiceModal)
            app.screen.dismiss("c")
            await pilot.pause()
            self.assertIs(app.sh, c_shell)
        self.assertEqual(settings.load_config()["tester"], "c")

    async def test_esc_at_the_welcome_keeps_the_default(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu), ask_exam=True)
        async with app.run_test(size=(100, 36)) as pilot:
            await pilot.pause()
            await pilot.press("escape")
            await pilot.pause()
            self.assertIsInstance(app.screen, tui_app.MenuScreen)
        self.assertEqual(
            settings.load_config(), {"tester": "py", "rank": "03"}
        )

    async def test_question_mark_lists_the_keys(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        async with app.run_test(size=(100, 40)) as pilot:
            await pilot.press("question_mark")
            await pilot.pause()
            self.assertIsInstance(app.screen, tui_app.HelpModal)
            await pilot.press("escape")
            await pilot.pause()
            self.assertIsInstance(app.screen, tui_app.MenuScreen)

    async def test_an_unexpected_error_lands_in_crash_log(self) -> None:
        from examshell.tui import crashlog

        def boom() -> None:
            raise ZeroDivisionError("on purpose")

        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        with self.assertRaises(ZeroDivisionError):
            async with app.run_test(size=(100, 36)) as pilot:
                app.call_later(boom)
                await pilot.pause()
        log = crashlog.pending()
        assert log is not None
        self.assertIn("ZeroDivisionError: on purpose", log)

    async def test_a_worker_crash_logs_where_it_broke(self) -> None:
        from examshell.tui import crashlog

        def boom() -> None:
            raise RuntimeError("boom in a worker")

        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        with self.assertRaises(Exception):
            async with app.run_test(size=(100, 36)) as pilot:
                app.run_worker(boom, thread=True)
                await pilot.pause(0.2)
        log = crashlog.pending()
        assert log is not None
        self.assertIn("RuntimeError: boom in a worker", log)
        self.assertIn("in boom", log)  # the frame, not just the summary

    async def test_a_crash_is_logged_and_offered_as_a_bug_report(
        self,
    ) -> None:
        from examshell import feedback
        from examshell.tui import crashlog

        try:
            raise RuntimeError("boom")
        except RuntimeError as exc:
            crashlog.record(exc, "PracticeScreen")
        log = crashlog.pending()
        assert log is not None
        self.assertIn("RuntimeError: boom", log)
        self.assertIn("where: PracticeScreen", log)
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        with mock.patch.object(
            feedback, "open_in_browser", return_value=True
        ) as opened:
            async with app.run_test(size=(100, 36)) as pilot:
                await pilot.pause()
                self.assertIsInstance(app.screen, tui_app.ConfirmModal)
                await pilot.press("y")
                await pilot.pause()
        self.assertIn("RuntimeError", opened.call_args[0][0])
        self.assertIsNone(crashlog.pending())  # answered: not asked again


@unittest.skipUnless(HAVE_TEXTUAL, "Textual not installed (optional)")
class TuiPaletteTests(_Isolated, unittest.IsolatedAsyncioTestCase):
    """ctrl+p: the settings and the options that are otherwise flags."""

    GRADING = {
        "Exam time limit",
        "Time per test",
        "Random tests per exercise",
        "C compiler",
        "Relaxed exam",
        "Blind grading",
        "Seed",
        "Strict imports",
        "Strict warnings",
        "Strict forbidden calls",
        "Valgrind",
        "Strict valgrind",
        "Solutions folder",
        "Switch exam",
    }

    def setUp(self) -> None:
        self.isolate()

    def _commands(self, app: Any) -> Dict[str, Any]:
        return {c.title: c for c in app.get_system_commands(app.screen)}

    async def test_the_menu_offers_settings_and_session_options(
        self,
    ) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            titles = set(self._commands(app))
        for title in (
            "Exam time limit",
            "Time per test",
            "Random tests per exercise",
            "Sync repo",
            "Auto-sync",
            "Relaxed exam",
            "Blind grading",
            "Strict imports",
            "Seed",
            "Solutions folder",
            "Settings",
            "Sync now",
            "Switch exam",
            "Feedback",
            "Theme",  # Textual's own stay
            "Quit",
        ):
            self.assertIn(title, titles)
        # only what the Python tester has
        self.assertNotIn("C compiler", titles)
        self.assertNotIn("Valgrind", titles)

    async def test_the_c_tester_offers_its_own_options(self) -> None:
        from c_exam import examshell as c_shell

        cfg = c_shell.default_config(no_update_check=True)
        app = tui_app.ExamShellApp(c_shell, cfg)
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            commands = self._commands(app)
            for title in (
                "C compiler",
                "Strict warnings",
                "Strict forbidden calls",
                "Valgrind",
                "Strict valgrind",
            ):
                self.assertIn(title, commands)
            self.assertNotIn("Strict imports", commands)
            commands["Strict valgrind"].callback()
            self.assertTrue(cfg.strict_valgrind)
            self.assertTrue(cfg.valgrind)  # like --strict-valgrind
            commands["Valgrind"].callback()
            self.assertFalse(cfg.valgrind)
            self.assertFalse(cfg.strict_valgrind)

    async def test_time_limit_through_the_palette_is_saved(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.press("ctrl+p")
            await pilot.pause()
            await pilot.press(*"Exam time limit")
            await pilot.pause(0.3)
            await pilot.press("down", "enter")
            await pilot.pause(0.2)
            self.assertIsInstance(app.screen, tui_app.PromptModal)
            await pilot.press("ctrl+u", *"45", "enter")
            await pilot.pause()
            self.assertEqual(app.cfg.time_limit, 45)
            # the same validation as the settings screen
            self._commands(app)["Time per test"].callback()
            await pilot.pause()
            await pilot.press("ctrl+u", *"0", "enter")
            await pilot.pause()
            self.assertEqual(app.cfg.timeout, 3)
        self.assertEqual(settings.load_config()["time_limit"], 45)
        self.assertNotIn("timeout", settings.load_config())

    async def test_an_open_settings_screen_shows_the_change(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.press("o")
            await pilot.pause()
            self._commands(app)["Random tests per exercise"].callback()
            await pilot.pause()
            await pilot.press("ctrl+u", *"9", "enter")
            await pilot.pause()
            menu = app.screen.query_one("#settings", OptionList)
            self.assertIn("9", str(menu.get_option("fuzz").prompt))

    async def test_session_options_change_cfg_but_not_config(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        other = os.path.join(self.rendu, "elsewhere")
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            commands = self._commands(app)
            with mock.patch.object(App, "notify") as notify:
                commands["Blind grading"].callback()
            self.assertTrue(app.cfg.blind)
            self.assertIn(
                "Blind grading: on (this session)",
                notify.call_args[0][0],
            )
            commands["Seed"].callback()
            await pilot.pause()
            await pilot.press("ctrl+u", *"42", "enter")
            await pilot.pause()
            self.assertEqual(app.cfg.seed, 42)
            commands["Solutions folder"].callback()
            await pilot.pause()
            await pilot.press("ctrl+u", *other, "enter")
            await pilot.pause()
            self.assertEqual(app.cfg.rendu, other)
            self.assertTrue(os.path.isdir(other))
            self.assertEqual(app.rendus["rendu"], other)
            # an exam switch keeps them, like the flags
            app.switch_exam("py04")
            self.assertTrue(app.cfg.blind)
            self.assertEqual(app.cfg.seed, 42)
            self.assertEqual(app.cfg.rendu, other)
        py_shell.use_rank("03")
        self.assertEqual(
            settings.load_config(), {"tester": "py", "rank": "04"}
        )

    async def test_a_running_exam_hides_what_could_change_it(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu), start="exam")
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            await pilot.press(*"alice", "enter")
            await pilot.pause()
            self.assertIsInstance(app.screen, tui_app.ExamScreen)
            titles = set(self._commands(app))
            self.assertFalse(titles & self.GRADING, titles & self.GRADING)
            self.assertNotIn("Settings", titles)
            self.assertNotIn("Sync now", titles)
            for title in ("Theme", "Keys", "Quit", "Auto-sync"):
                self.assertIn(title, titles)

    async def test_the_exam_stays_strict_after_a_toggle(self) -> None:
        cfg = _cfg(self.rendu, strict_imports=True)
        app = tui_app.ExamShellApp(py_shell, cfg)
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            self._commands(app)["Strict imports"].callback()
            self.assertFalse(cfg.strict_imports)
            await self._start_exam(app, pilot)
            exam = app.screen
            assert isinstance(exam, tui_app.ExamScreen)
            self.assertTrue(getattr(exam.run.cfg, "strict_imports"))

    async def test_relaxed_exam_is_a_snapshot(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            self._commands(app)["Relaxed exam"].callback()
            await self._start_exam(app, pilot)
            exam = app.screen
            assert isinstance(exam, tui_app.ExamScreen)
            self.assertTrue(exam.run.cfg.relaxed)
            self.assertIsNot(exam.run.cfg, app.cfg)

    async def _start_exam(self, app: Any, pilot: Any) -> None:
        app.push_screen(tui_app.ExamScreen())
        await pilot.pause()
        await pilot.press(*"alice", "enter")
        await pilot.pause()

    async def test_switch_exam_from_practice_goes_back_to_the_menu(
        self,
    ) -> None:
        from c_exam import examshell as c_shell

        app = tui_app.ExamShellApp(
            py_shell, _cfg(self.rendu), start=("practice", "py_inter")
        )
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            self._commands(app)["Switch exam"].callback()
            await pilot.pause()
            app.screen.dismiss("c")
            await pilot.pause()
            self.assertIs(app.sh, c_shell)
            self.assertIsInstance(app.screen, tui_app.MenuScreen)


@unittest.skipUnless(HAVE_TEXTUAL, "Textual not installed (optional)")
class TuiClipboardTests(_Isolated, unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.isolate()

    async def test_language_change_keeps_empty_search_preview_empty(
        self,
    ) -> None:
        from textual.widgets import Input

        app = tui_app.ExamShellApp(
            py_shell, _cfg(self.rendu), start="practice"
        )
        async with app.run_test(size=(140, 36)) as pilot:
            await pilot.pause()
            screen = app.screen
            screen.query_one(Input).value = "no-such-exercise-zzzzz"
            await pilot.pause()
            self.assertEqual(screen.query_one(DataTable).row_count, 0)
            app.set_subject_lang("fr")
            await pilot.pause()
            self.assertIn(
                "no exercise matches",
                str(screen.query_one("#preview").render()),
            )
            self.assertIsNone(screen.query_one("#preview-pane").border_title)

    async def test_copy_and_paste_use_the_system_clipboard(self) -> None:
        app = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        with mock.patch.object(
            clipboard, "copy", return_value=True
        ) as copy, mock.patch.object(clipboard, "paste", return_value="sys"):
            app.copy_to_clipboard("hello")
            copy.assert_called_once_with("hello")
            self.assertEqual(app.clipboard, "sys")
        # no system clipboard here: what was copied inside the app
        self.assertEqual(app.clipboard, "hello")

    async def _right_click(self, app: Any, pilot: Any, wid: str) -> None:
        """A right-click through the app, like the terminal driver's
        (Pilot.click hands its events straight to the screen)."""
        x, y = app.screen.query_one(wid).region.center
        for kind in (events.MouseDown, events.MouseUp):
            app.post_message(
                kind(None, x, y, 0, 0, 3, False, False, False, x, y)
            )
        await pilot.pause()

    def _menu_ids(self, app: Any) -> List[Optional[str]]:
        menu = app.screen.query_one("#context-menu", OptionList)
        return [
            menu.get_option_at_index(i).id for i in range(menu.option_count)
        ]

    async def test_right_click_on_a_selection_offers_copy(self) -> None:
        app = tui_app.ExamShellApp(
            py_shell, _cfg(self.rendu), start=("practice", "py_inter")
        )
        async with app.run_test(size=(140, 36)) as pilot:
            await pilot.pause()
            practice = app.screen
            # nothing selected, not over a subject: nothing to offer
            await self._right_click(app, pilot, "#results")
            self.assertIs(app.screen, practice)
            practice.query_one("#subject").text_select_all()
            await pilot.pause()
            await self._right_click(app, pilot, "#subject")
            self.assertIsInstance(app.screen, tui_app.ContextMenu)
            self.assertEqual(self._menu_ids(app)[0], "copy")
            # the right-click kept the selection it was made on
            self.assertTrue(practice.get_selected_text())
            await pilot.press("enter")
            await pilot.pause()
            self.assertIs(app.screen, practice)
            self.assertIn("Assignment name", app.clipboard)

    async def test_right_click_on_the_subject_switches_its_language(
        self,
    ) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        os.makedirs(os.path.join(tmp.name, "fr"))
        with open(os.path.join(tmp.name, "fr", "py_inter.txt"), "w") as fh:
            fh.write("Écrivez une fonction.\n")
        app = tui_app.ExamShellApp(
            py_shell, _cfg(self.rendu), start=("practice", "py_inter")
        )
        with mock.patch.object(subject_lang, "SUBJECTS_DIR", tmp.name):
            async with app.run_test(size=(140, 36)) as pilot:
                await pilot.pause()
                practice = app.screen
                await self._right_click(app, pilot, "#subject")
                self.assertEqual(
                    self._menu_ids(app),
                    ["lang:" + code for code, _ in subject_lang.LANGUAGES],
                )
                app.screen.dismiss("lang:fr")
                await pilot.pause()
                self.assertIs(app.screen, practice)
                shown = practice.query_one("#subject").render()
                self.assertIn("Écrivez une fonction.", str(shown))
                # the header stays English, like the real exam's
                self.assertIn("Assignment name", str(shown))
        self.assertEqual(settings.load_config()["subject_lang"], "fr")
        # the next start opens on it
        again = tui_app.ExamShellApp(py_shell, _cfg(self.rendu))
        self.assertEqual(again.subject_lang, "fr")


class TuiFallbackTests(unittest.TestCase):
    def test_falls_back_with_a_reason_when_unavailable(self) -> None:
        args = argparse.Namespace(exam=False, practice=None)
        with mock.patch.object(
            tui, "available", return_value=False
        ), mock.patch.object(ui, "warn") as warn:
            self.assertIsNone(shell_common.run_tui(py_shell, _cfg("r"), args))
        self.assertIn("normal interface", warn.call_args[0][0])

    def test_reason_names_the_python_version_or_textual(self) -> None:
        reason = tui.why_unavailable()
        self.assertTrue("Python 3.9" in reason or "textual" in reason.lower())
        if sys.version_info < (3, 9):
            self.assertFalse(tui.available())


if __name__ == "__main__":
    unittest.main()
