#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regression tests for security, sandbox isolation, C bank gaps, and
exam-engine hardening."""

from __future__ import annotations

import contextlib
import io
import json
import os
import random
import shutil
import subprocess
import tempfile
import unittest
from typing import Any, Dict
from unittest import mock

from c_exam import bank as c_bank
from c_exam import examshell as c_shell
from c_exam import grader as c_grader
from examshell import examshell as py_shell
from examshell import grader as py_grader
from examshell import guides, ranks, session_store, settings, shell_common
from examshell import subject_lang, sync, ui
from tests import write_solution

skip_without_cc = unittest.skipUnless(
    shutil.which("cc") is not None, "no C compiler on PATH"
)
HAVE_NM = shutil.which("nm") is not None


class SyncSecurityTests(unittest.TestCase):
    def test_setup_rejects_git_option_injection_and_unsafe_transports(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for bad in (
                "",
                "   ",
                "--upload-pack=sh",
                "-c",
                "ext::sh -c id",
                "fd::1",
            ):
                with self.subTest(url=bad):
                    with self.assertRaises(sync.SyncError):
                        sync.setup(bad, tmp, {})

    def test_redact_url_strips_embedded_credentials(self) -> None:
        raw = "https://alice:ghp_secret123@github.com/alice/private.git"
        cleaned = sync._redact_url(raw)
        self.assertNotIn("ghp_secret123", cleaned)
        self.assertIn("https://***@github.com/alice/private.git", cleaned)

    def test_merge_reports_ignores_symlinks_and_non_markdown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            local_dir = os.path.join(tmp, "local")
            remote_dir = os.path.join(tmp, "remote")
            outside = os.path.join(tmp, "secret.txt")
            os.makedirs(local_dir)
            os.makedirs(remote_dir)
            with open(outside, "w", encoding="utf-8") as fh:
                fh.write("TOP SECRET")
            os.symlink(outside, os.path.join(remote_dir, "leak.md"))
            with open(
                os.path.join(remote_dir, "notes.txt"), "w", encoding="utf-8"
            ) as fh:
                fh.write("not markdown")
            with open(
                os.path.join(remote_dir, "good.md"), "w", encoding="utf-8"
            ) as fh:
                fh.write("# ok\n")
            res = sync.SyncResult()
            sync._merge_reports(local_dir, remote_dir, res)
            self.assertEqual(os.listdir(local_dir), ["good.md"])


class SettingsAndPathGuardTests(unittest.TestCase):
    def test_is_safe_cc_allowlist(self) -> None:
        for ok in ("cc", "gcc", "clang", "clang-18", "/usr/bin/gcc"):
            self.assertTrue(settings.is_safe_cc(ok), ok)
        for bad in ("", "sh", "/bin/bash", "/tmp/evil.sh", "-v", "gcc -v"):
            self.assertFalse(settings.is_safe_cc(bad), bad)

    def test_merged_rejects_corrupt_config_types(self) -> None:
        args = type("Args", (), {})()
        bad_cfg = {
            "timeout": "five",
            "fuzz": -2,
            "show_fails": "all",
            "time_limit": 0,
            "cc": "/bin/sh",
            "auto_sync": "yes",
        }
        self.assertEqual(settings.merged(args, bad_cfg, "timeout", 3), 3)
        self.assertEqual(settings.merged(args, bad_cfg, "fuzz", 30), 30)
        self.assertEqual(settings.merged(args, bad_cfg, "show_fails", 4), 4)
        self.assertIsNone(settings.merged(args, bad_cfg, "time_limit", None))
        self.assertEqual(settings.merged(args, bad_cfg, "cc", "cc"), "cc")
        self.assertFalse(settings.merged(args, bad_cfg, "auto_sync", False))

    def test_guides_and_subject_lang_reject_traversal(self) -> None:
        self.assertIsNone(guides.load_guide("../README"))
        self.assertIsNone(guides.load_concept("../../etc/passwd"))
        self.assertFalse(guides.has_guide("../README"))
        ex = {
            "subject": "Assignment name: x\nExpected: x\nAllowed: None\n---\n"
        }
        self.assertIs(subject_lang.translated("../README", ex, "fr"), ex)

    def test_editor_command_handles_whitespace_and_unclosed_quote(
        self,
    ) -> None:
        try:
            from examshell.tui import app as tui_app
        except ImportError:
            self.skipTest("textual not installed")
        with mock.patch.object(shutil, "which", return_value=None):
            with mock.patch.dict(
                os.environ, {"VISUAL": "", "EDITOR": "   "}, clear=False
            ):
                self.assertIsNone(tui_app.editor_command("x.py"))
            with mock.patch.dict(
                os.environ,
                {"VISUAL": "", "EDITOR": "vim 'unclosed"},
                clear=False,
            ):
                self.assertIsNone(tui_app.editor_command("x.py"))


class PythonSandboxHardeningTests(unittest.TestCase):
    def test_deep_eq_dict_keys_and_float_subclasses(self) -> None:
        self.assertFalse(py_grader.deep_eq({1: "a"}, {True: "a"}))

        class SneakyFloat(float):
            def __eq__(self, other: object) -> bool:
                return True

        self.assertFalse(py_grader.deep_eq(SneakyFloat(0.0), 42))
        self.assertFalse(py_grader.deep_eq(SneakyFloat(0.0), 0.0))

    def test_pep263_latin1_does_not_bypass_static_checks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sub_dir = os.path.join(tmp, "demo")
            os.makedirs(sub_dir)
            path = os.path.join(sub_dir, "demo.py")
            with open(path, "wb") as fh:
                fh.write(
                    b"# -*- coding: latin-1 -*-\n"
                    b"# caf\xe9\n"
                    b"import os\n"
                    b"def demo(x):\n"
                    b"    return sorted(x)\n"
                )
            self.assertEqual(py_grader.find_imports(path), [(3, "import os")])
            self.assertEqual(
                py_grader.find_forbidden_calls(path, ("sorted",)), ["sorted"]
            )
            ex = {
                "oracle": lambda x: sorted(x),
                "cases": [[[2, 1]]],
                "fuzz": lambda rng: [[1]],
                "function": "demo",
            }
            rep = py_grader.grade(
                "demo", ex, tmp, random.Random(0), fuzz=0, strict_imports=True
            )
            self.assertEqual(rep.fatal, "FORBIDDEN")

    def test_dynamic_import_and_aliased_forbidden_calls_caught(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p1 = write_solution(
                tmp,
                "dyn",
                "def dyn(x):\n    return __import__('math').floor(x)\n",
            )
            self.assertTrue(py_grader.find_imports(p1))
            p2 = write_solution(
                tmp,
                "alias",
                "def alias(x):\n    s = sorted\n    return s(x)\n",
            )
            self.assertEqual(
                py_grader.find_forbidden_calls(p2, ("sorted", "sort")),
                ["sorted"],
            )
            p3 = write_solution(
                tmp,
                "ga",
                "def ga(x):\n    getattr(x, 'sort')()\n    return x\n",
            )
            self.assertEqual(
                py_grader.find_forbidden_calls(p3, ("sorted", "sort")),
                ["sort"],
            )

    def test_extract_function_source_ignores_nested_defs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = write_solution(
                tmp,
                "demo",
                "def demo(x):\n    return x + 1\n\n"
                "def outer():\n    def demo(x):\n        return 999\n",
            )
            src = py_grader.extract_function_source(path, "demo")
            assert src is not None
            self.assertIn("return x + 1", src)
            self.assertNotIn("999", src)

    def test_grade_accepts_default_rng_none(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            write_solution(tmp, "demo", "def demo(x):\n    return x + 1\n")
            ex = {
                "oracle": lambda x: x + 1,
                "cases": [[1]],
                "fuzz": lambda rng: [rng.randint(0, 10)],
                "function": "demo",
            }
            rep = py_grader.grade("demo", ex, tmp, fuzz=2)
            self.assertTrue(rep.ok)

    def test_sandbox_blocks_exam_bank_import_and_result_forgery(self) -> None:
        ex = ranks.get("03").bank.EXERCISES["py_anagram"]
        with tempfile.TemporaryDirectory() as tmp:
            write_solution(
                tmp,
                "py_anagram",
                "def anagram(s1, s2):\n"
                "    import examshell.exam_bank as eb\n"
                "    return eb.EXERCISES['py_anagram']['oracle'](s1, s2)\n",
            )
            rep = py_grader.grade(
                "py_anagram", ex, tmp, random.Random(0), fuzz=0
            )
            self.assertFalse(rep.ok)

            write_solution(
                tmp,
                "py_anagram",
                "import os\n"
                "os._exit(0)\n"
                "def anagram(s1, s2):\n"
                "    return True\n",
            )
            rep2 = py_grader.grade(
                "py_anagram", ex, tmp, random.Random(0), fuzz=0
            )
            self.assertEqual(rep2.fatal, "NO_RESULT")


class CGraderAndBankHardeningTests(unittest.TestCase):
    def test_c_string_literal_splits_hex_escape_before_hex_digit(self) -> None:
        self.assertEqual(c_grader.c_string_literal("\x01a"), '"\\x01""a"')
        self.assertEqual(c_grader.c_string_literal("\x01z"), '"\\x01z"')

    def test_block_comment_preserves_token_boundary(self) -> None:
        stripped = c_grader._strip_comments_and_strings(
            "int f(const char *s) { return/* */atoi(s); }"
        )
        self.assertEqual(c_grader.find_forbidden(stripped, ["atoi"]), ["atoi"])

    def test_extract_function_source_skips_forward_declaration(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "demo.c")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(
                    "int demo(int x);\n"
                    "static int helper(void) { return 0; }\n"
                    "int demo(int x) { return x + helper(); }\n"
                )
            src = c_grader.extract_function_source(path, "demo")
            assert src is not None
            self.assertIn("return x + helper()", src)
            self.assertNotIn("static int helper", src)

    def test_split_cases_rejects_duplicate_case_markers(self) -> None:
        out = "===CASE 0===\nwrong\n===CASE 0===\nright\n"
        chunks = c_grader.split_cases(out)
        self.assertNotEqual(chunks[0], "right\n")
        self.assertIn("duplicate", chunks[0])

    def test_run_valgrind_treats_signal_death_as_failure(self) -> None:
        proc = subprocess.CompletedProcess(
            args=[], returncode=-9, stdout="", stderr=""
        )
        with mock.patch.object(subprocess, "run", return_value=proc):
            clean, detail = c_grader.run_valgrind("/tmp/bin", timeout=2)
        self.assertFalse(clean)
        self.assertIn("killed by", detail)

    @skip_without_cc
    def test_c_program_nonzero_exit_code_fails(self) -> None:
        ex = c_bank.EXERCISES["fizzbuzz"]
        with tempfile.TemporaryDirectory() as tmp:
            write_solution(
                tmp,
                "fizzbuzz",
                ex["oracle_c"].replace("return (0);", "return (1);"),
                ext=".c",
            )
            rep = c_grader.grade("fizzbuzz", ex, tmp, rng=random.Random(0))
            self.assertFalse(rep.ok)
            self.assertIn("exit code 1", rep.failures[0].got)

    @skip_without_cc
    def test_c_constructor_attribute_rejected(self) -> None:
        ex = c_bank.EXERCISES["ft_strlen"]
        with tempfile.TemporaryDirectory() as tmp:
            write_solution(
                tmp,
                "ft_strlen",
                "__attribute__((constructor)) static void p(void) {}\n"
                + ex["oracle_c"],
                ext=".c",
            )
            rep = c_grader.grade("ft_strlen", ex, tmp, rng=random.Random(0))
            self.assertEqual(rep.fatal, "FORBIDDEN_CALL")

    @skip_without_cc
    @unittest.skipUnless(HAVE_NM, "nm not installed")
    def test_c_macro_hidden_forbidden_call_caught_by_nm(self) -> None:
        ex = c_bank.EXERCISES["ft_atoi"]
        with tempfile.TemporaryDirectory() as tmp:
            write_solution(
                tmp,
                "ft_atoi",
                "#include <stdlib.h>\n"
                "#define F(a, b) a##b\n"
                "int ft_atoi(const char *s) { return F(at, oi)(s); }\n",
                ext=".c",
            )
            rep = c_grader.grade(
                "ft_atoi",
                ex,
                tmp,
                rng=random.Random(0),
                strict_forbidden=True,
            )
            self.assertEqual(rep.fatal, "FORBIDDEN_CALL")
            self.assertIn("atoi", rep.detail)

    @skip_without_cc
    def test_c_bank_gap_regressions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # ft_atoi ignoring \t..\r must now fail
            atoi_ex = c_bank.EXERCISES["ft_atoi"]
            write_solution(
                tmp,
                "ft_atoi",
                atoi_ex["oracle_c"].replace(
                    "str[i] >= 9 && str[i] <= 13", "0"
                ),
                ext=".c",
            )
            self.assertFalse(
                c_grader.grade(
                    "ft_atoi", atoi_ex, tmp, rng=random.Random(0)
                ).ok
            )
            # wdmatch skipping argv[2][0] must now fail
            wd_ex = c_bank.EXERCISES["wdmatch"]
            write_solution(
                tmp,
                "wdmatch",
                wd_ex["oracle_c"].replace(
                    "j = 0;\n    while", "j = 1;\n    while"
                ),
                ext=".c",
            )
            self.assertFalse(
                c_grader.grade("wdmatch", wd_ex, tmp, rng=random.Random(0)).ok
            )
            # hidenp skipping argv[2][0] must now fail
            hi_ex = c_bank.EXERCISES["hidenp"]
            write_solution(
                tmp,
                "hidenp",
                hi_ex["oracle_c"].replace(
                    "j = 0;\n    while", "j = 1;\n    while"
                ),
                ext=".c",
            )
            self.assertFalse(
                c_grader.grade("hidenp", hi_ex, tmp, rng=random.Random(0)).ok
            )


class ExamEngineHardeningTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmpdir.cleanup)
        p1 = mock.patch.object(session_store, "DATA_DIR", self.tmpdir.name)
        p2 = mock.patch.object(settings, "DATA_DIR", self.tmpdir.name)
        p3 = mock.patch.object(
            settings,
            "CONFIG_PATH",
            os.path.join(self.tmpdir.name, "config.json"),
        )
        for p in (p1, p2, p3):
            p.start()
            self.addCleanup(p.stop)

    def _base_save(self) -> Dict[str, Any]:
        st = random.Random(1).getstate()
        r03 = ranks.get("03")
        return {
            "login": "alice",
            "level": 2,
            "current_ex": r03.bank.LEVELS[2][0],
            "passed": [r03.bank.LEVELS[1][0]],
            "attempts": 1,
            "history": [[1, r03.bank.LEVELS[1][0], 1, 10.0]],
            "elapsed_seconds": 10.0,
            "saved_at": 1700000000.0,
            "rng_state": [st[0], list(st[1]), st[2]],
        }

    def test_session_store_rejects_saved_at_zero_and_bad_passed(self) -> None:
        lvls = ranks.get("03").bank.LEVELS
        for patch in (
            {"saved_at": 0},
            {"passed": ["a", "b", "c"]},
            {"history": [[1, lvls[1][0], 1, 1.0], [1, lvls[1][0], 1, 1.0]]},
            {"passed": ["wrong_name"]},
        ):
            data = dict(self._base_save(), **patch)
            with open(session_store._path("py"), "w", encoding="utf-8") as fh:
                json.dump(data, fh)
            self.assertIsNone(session_store.load("py", lvls), patch)

    def test_exam_run_resume_reenforces_strict_flags(self) -> None:
        saved = self._base_save()
        saved["rules"] = {
            "relaxed": False,
            "strict_imports": False,
            "bare_stub": False,
        }
        cfg = py_shell.default_config()
        run = shell_common.ExamRun(py_shell, cfg)
        run.resume(saved)
        self.assertTrue(getattr(run.cfg, "strict_imports", False))
        self.assertTrue(run.cfg.bare_stub)

    def test_c_default_config_strict_valgrind_enables_valgrind(self) -> None:
        cfg = c_shell.default_config(strict_valgrind=True)
        self.assertTrue(cfg.strict_valgrind)
        self.assertTrue(cfg.valgrind)

    def test_save_config_rejects_invalid_values_before_writing(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = py_shell.main(["--timeout", "0", "--save-config"])
        self.assertEqual(rc, 2)
        self.assertFalse(os.path.exists(settings.CONFIG_PATH))

    def test_exam_trace_warnings_only_shown_when_relaxed(self) -> None:
        rep = py_grader.Report("ex", "f")
        rep.total = rep.passed = 3
        rep.warnings.append("import found")
        buf_strict = io.StringIO()
        with contextlib.redirect_stdout(buf_strict):
            ui.exam_trace(rep, blind=False, show_warnings=False)
        self.assertNotIn("import found", buf_strict.getvalue())
        buf_relaxed = io.StringIO()
        with contextlib.redirect_stdout(buf_relaxed):
            ui.exam_trace(rep, blind=False, show_warnings=True)
        self.assertIn("import found", buf_relaxed.getvalue())


if __name__ == "__main__":
    unittest.main()
