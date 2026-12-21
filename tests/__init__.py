"""Every test runs against a throwaway data folder: settings.DATA_DIR is
read from EXAMSHELL_HOME at import time, so setting it here (the package
is imported before any test module) keeps stats, saved exams, exam draws
and the update-check cache out of the real ~/.examshell even when a test
forgets to patch DATA_DIR itself."""

import atexit
import os
import shutil
import tempfile
import unittest

_home = tempfile.mkdtemp(prefix="examshell-tests-")
os.environ["EXAMSHELL_HOME"] = _home
atexit.register(shutil.rmtree, _home, True)


def chdir_temp(test: unittest.TestCase) -> str:
    """Run `test` in a throwaway working directory. main() and switching
    exams touch the other tester's default folder (``rendu`` /
    ``c_rendu``, relative to the working directory) — the migration
    would move files in the repo's own folders otherwise."""
    tmp = tempfile.TemporaryDirectory()
    test.addCleanup(tmp.cleanup)
    test.addCleanup(os.chdir, os.getcwd())
    os.chdir(tmp.name)
    return tmp.name


def write_solution(rendu: str, name: str, text: str, ext: str = ".py") -> str:
    """Write a student's solution where the testers look for it:
    <rendu>/<name>/<name><ext>. Returns the path."""
    from examshell import layout

    path = layout.exercise_path(rendu, name, ext)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path
