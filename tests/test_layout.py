from __future__ import annotations

import json
import os
import tempfile
import unittest
from unittest import mock
from typing import Dict

from c_exam import examshell as c_shell
from examshell import examshell as py_shell
from examshell import layout, shell_common, sync


class LayoutTests(unittest.TestCase):
    def test_exercise_path(self) -> None:
        self.assertEqual(
            layout.exercise_path("r", "py_inter", ".py"),
            os.path.join("r", "py_inter", "py_inter.py"),
        )

    def test_flat_path(self) -> None:
        self.assertEqual(
            layout.flat_path("r", "py_inter", ".py"),
            os.path.join("r", "py_inter.py"),
        )

    def test_missing_detail_points_at_flat_file(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "py_inter.py"), "w").close()
            text = layout.missing_detail(d, "py_inter", ".py")
        self.assertTrue(text.startswith("expected "))
        self.assertIn("found", text)
        self.assertIn("move it into its folder", text)
        self.assertIn("push the whole folder", text)

    def test_missing_detail_without_flat_file(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            text = layout.missing_detail(d, "py_inter", ".py")
        self.assertNotIn("found", text)
        self.assertIn("push the whole folder", text)

    def test_checklist_has_four_lines(self) -> None:
        lines = layout.checklist("r/x/x.py")
        self.assertEqual(len(lines), 4)
        self.assertIn("r/x/x.py", lines[1])


def _put(root: str, rel: str, text: str = "x\n") -> str:
    path = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


def _read(root: str, rel: str) -> str:
    with open(os.path.join(root, *rel.split("/")), encoding="utf-8") as fh:
        return fh.read()


class MigrateTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name

    def test_moves_flat_files(self) -> None:
        _put(self.root, "py_inter.py", "a")
        result = layout.migrate(self.root, ["py_inter", "py_union"], ".py", {})
        self.assertEqual(result.moved, ["py_inter.py"])
        self.assertEqual(result.conflicts, [])
        self.assertEqual(_read(self.root, "py_inter/py_inter.py"), "a")
        self.assertFalse(
            os.path.exists(os.path.join(self.root, "py_inter.py"))
        )

    def test_conflict_leaves_both(self) -> None:
        _put(self.root, "py_inter.py", "old")
        _put(self.root, "py_inter/py_inter.py", "new")
        result = layout.migrate(self.root, ["py_inter"], ".py", {})
        self.assertEqual(result.moved, [])
        self.assertEqual(result.conflicts, ["py_inter.py"])
        self.assertEqual(_read(self.root, "py_inter.py"), "old")
        self.assertEqual(_read(self.root, "py_inter/py_inter.py"), "new")

    def test_second_run_moves_nothing(self) -> None:
        _put(self.root, "py_inter.py")
        layout.migrate(self.root, ["py_inter"], ".py", {})
        again = layout.migrate(self.root, ["py_inter"], ".py", {})
        self.assertEqual(again, layout.Migration([], []))

    def test_ignores_archive_and_unknown_names(self) -> None:
        _put(self.root, "archive/py_inter.py", "keep")
        _put(self.root, "notes.py", "mine")
        _put(self.root, ".hidden/py_inter.py", "keep")
        result = layout.migrate(self.root, ["py_inter"], ".py", {})
        self.assertEqual(result, layout.Migration([], []))
        self.assertEqual(_read(self.root, "archive/py_inter.py"), "keep")
        self.assertEqual(_read(self.root, "notes.py"), "mine")

    def test_c_header_moves_with_its_file(self) -> None:
        _put(self.root, "sort_list.c", "c")
        _put(self.root, "list.h", "h")
        result = layout.migrate(
            self.root, ["sort_list"], ".c", {"sort_list": "list.h"}
        )
        self.assertEqual(result.moved, ["sort_list.c"])
        self.assertEqual(_read(self.root, "sort_list/list.h"), "h")
        self.assertFalse(os.path.exists(os.path.join(self.root, "list.h")))

    def test_shared_header_is_copied_while_still_needed(self) -> None:
        headers: Dict[str, str] = {"a": "list.h", "b": "list.h"}
        _put(self.root, "a.c", "a")
        _put(self.root, "b.c", "b")
        _put(self.root, "b/b.c", "mine")  # conflict: b.c stays flat
        _put(self.root, "list.h", "h")
        result = layout.migrate(self.root, ["a", "b"], ".c", headers)
        self.assertEqual(result.moved, ["a.c"])
        self.assertEqual(result.conflicts, ["b.c"])
        self.assertEqual(_read(self.root, "a/list.h"), "h")
        self.assertEqual(_read(self.root, "list.h"), "h")  # b.c needs it

    def test_shared_header_goes_to_every_folder(self) -> None:
        headers = {"a": "list.h", "b": "list.h"}
        _put(self.root, "a.c")
        _put(self.root, "b.c")
        _put(self.root, "list.h", "h")
        layout.migrate(self.root, ["a", "b"], ".c", headers)
        self.assertEqual(_read(self.root, "a/list.h"), "h")
        self.assertEqual(_read(self.root, "b/list.h"), "h")
        self.assertFalse(os.path.exists(os.path.join(self.root, "list.h")))

    def test_existing_folder_header_is_never_overwritten(self) -> None:
        _put(self.root, "a.c")
        _put(self.root, "list.h", "flat")
        _put(self.root, "a/list.h", "mine")
        layout.migrate(self.root, ["a"], ".c", {"a": "list.h"})
        self.assertEqual(_read(self.root, "a/list.h"), "mine")
        self.assertEqual(_read(self.root, "list.h"), "flat")

    def test_migration_renames_sync_state(self) -> None:
        _put(self.root, "py_inter.py")
        state = os.path.join(self.root, sync.SOLUTION_STATE)
        with open(state, "w", encoding="utf-8") as fh:
            json.dump(
                {"seen": ["py_inter.py"], "removed": {"py_union.py": 5.0}},
                fh,
            )
        sync.rename_seen(
            self.root,
            {
                "py_inter.py": "py_inter/py_inter.py",
                "py_union.py": "py_union/py_union.py",
            },
        )
        with open(state, encoding="utf-8") as fh:
            data = json.load(fh)
        self.assertEqual(data["seen"], ["py_inter/py_inter.py"])
        self.assertEqual(data["removed"], {"py_union/py_union.py": 5.0})

    def test_rename_seen_without_state_file_is_a_noop(self) -> None:
        sync.rename_seen(self.root, {"a.py": "a/a.py"})
        self.assertFalse(
            os.path.exists(os.path.join(self.root, sync.SOLUTION_STATE))
        )


class _Cfg:
    def __init__(self, rendu: str) -> None:
        self.rendu = rendu


class MigrateLayoutTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name

    def test_python_notice_and_state(self) -> None:
        _put(self.root, "py_inter.py")
        _put(self.root, sync.SOLUTION_STATE, '{"seen": ["py_inter.py"]}')
        notice = shell_common.migrate_layout(
            py_shell,
            _Cfg(self.root),  # type: ignore[arg-type]
        )
        self.assertEqual(
            notice, "Python: moved 1 solution into its exercise folder"
        )
        self.assertIn(
            "py_inter/py_inter.py", _read(self.root, sync.SOLUTION_STATE)
        )

    def test_nothing_to_do_is_silent(self) -> None:
        self.assertIsNone(
            shell_common.migrate_layout(
                py_shell,
                _Cfg(self.root),  # type: ignore[arg-type]
            )
        )

    def test_c_conflict_notice_and_header(self) -> None:
        _put(self.root, "sort_list.c")
        _put(self.root, "list.h", "h")
        _put(self.root, "ft_list_size.c")
        _put(self.root, "ft_list_size/ft_list_size.c", "mine")
        notice = shell_common.migrate_layout(
            c_shell,
            _Cfg(self.root),  # type: ignore[arg-type]
        )
        assert notice is not None
        flat = os.path.join(self.root, "ft_list_size.c")
        target = os.path.join(self.root, "ft_list_size", "ft_list_size.c")
        self.assertEqual(
            notice,
            "C: moved 1 solution into its exercise folder; left in place: "
            "%s (%s already exists) — keep the copy that is yours, "
            "delete the other" % (flat, target),
        )
        self.assertEqual(_read(self.root, "sort_list/list.h"), "h")

    def test_conflict_alone_does_not_say_moved_0(self) -> None:
        _put(self.root, "py_inter.py", "flat")
        _put(self.root, "py_inter/py_inter.py", "folder")
        notice = shell_common.migrate_layout(
            py_shell,
            _Cfg(self.root),  # type: ignore[arg-type]
        )
        assert notice is not None
        self.assertTrue(notice.startswith("Python: left in place: "))
        self.assertNotIn("moved", notice)
        self.assertIn(os.path.join(self.root, "py_inter.py"), notice)
        # both copies stay: the student decides
        self.assertEqual(_read(self.root, "py_inter.py"), "flat")
        self.assertEqual(_read(self.root, "py_inter/py_inter.py"), "folder")

    def test_plural_and_many_conflicts_are_cut_short(self) -> None:
        names = [
            "ft_strlen",
            "ft_strcpy",
            "ft_swap",
            "ft_putstr",
            "ft_atoi",
            "ft_strdup",
            "ft_strrev",
        ]
        for name in names[:5]:
            _put(self.root, name + ".c", "flat")
            _put(self.root, "%s/%s.c" % (name, name), "folder")
        for name in names[5:]:
            _put(self.root, name + ".c")
        notice = shell_common.migrate_layout(
            c_shell,
            _Cfg(self.root),  # type: ignore[arg-type]
        )
        assert notice is not None
        self.assertTrue(
            notice.startswith(
                "C: moved 2 solutions into their exercise folders; "
                "left in place: "
            ),
            notice,
        )
        self.assertIn("and 2 more (their folder already holds", notice)
        self.assertEqual(notice.count(self.root), 3)

    def test_c_header_in_sync_state_follows_the_move(self) -> None:
        _put(self.root, "sort_list.c")
        _put(self.root, "list.h", "h")
        _put(
            self.root,
            sync.SOLUTION_STATE,
            '{"seen": ["sort_list.c", "list.h"], "removed": {}}',
        )
        shell_common.migrate_layout(
            c_shell,
            _Cfg(self.root),  # type: ignore[arg-type]
        )
        seen = json.loads(_read(self.root, sync.SOLUTION_STATE))["seen"]
        self.assertTrue(seen)
        for name in seen:
            self.assertTrue(
                os.path.isfile(os.path.join(self.root, name)), name
            )

    def test_other_rank_flat_file_moves(self) -> None:
        from examshell import ranks

        r4 = list(ranks.get("04").exercises)
        r3 = set(ranks.get("03").all_exercises())
        name = next(n for n in r4 if n not in r3)
        _put(self.root, name + ".py")
        py_shell.use_rank("03")
        self.addCleanup(py_shell.use_rank, None)
        notice = shell_common.migrate_layout(
            py_shell,
            _Cfg(self.root),  # type: ignore[arg-type]
        )
        self.assertEqual(
            notice, "Python: moved 1 solution into its exercise folder"
        )
        self.assertTrue(
            os.path.isfile(os.path.join(self.root, name, name + ".py"))
        )

    def test_state_save_failure_returns_notice(self) -> None:
        _put(self.root, "py_inter.py")
        _put(self.root, sync.SOLUTION_STATE, '{"seen": ["py_inter.py"]}')
        with mock.patch.object(
            sync, "rename_seen", side_effect=OSError("disk full")
        ):
            notice = shell_common.migrate_layout(
                py_shell,
                _Cfg(self.root),  # type: ignore[arg-type]
            )
        assert notice is not None
        self.assertIn("couldn't update the sync state", notice)


if __name__ == "__main__":
    unittest.main()
