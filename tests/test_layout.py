from __future__ import annotations

import os
import tempfile
import unittest

from examshell import layout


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


if __name__ == "__main__":
    unittest.main()
