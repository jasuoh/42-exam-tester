#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""examshell/sync.py — two "devices" (separate data dirs and solution folders)
syncing through a local bare git repository. Needs git."""

from __future__ import annotations

import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from typing import Any, Dict, List, Optional, Tuple, cast
from unittest import mock

from examshell import session_store, shell_common, sync
from examshell.shell_common import Session

HAVE_GIT = shutil.which("git") is not None
PY = "py_inter/py_inter.py"  # a solution, as sync keys it
KNOWN = shell_common.sync_exercise_files()


class Device(object):
    def __init__(self, root: str, name: str) -> None:
        self.name = name
        self.data = os.path.join(root, name, "home")
        self.dirs = {
            "rendu": os.path.join(root, name, "rendu"),
            "c_rendu": os.path.join(root, name, "c_rendu"),
        }
        os.makedirs(self.data)

    def setup(self, url: str) -> sync.SyncResult:
        return sync.setup(
            url, self.data, self.dirs, device=self.name, exercise_files=KNOWN
        )

    def sync(self) -> sync.SyncResult:
        return sync.sync(
            self.data, self.dirs, device=self.name, exercise_files=KNOWN
        )

    def write(self, slot: str, name: str, text: str, mtime: float) -> str:
        path = os.path.join(self.dirs[slot], name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            fh.write(text)
        os.utime(path, (mtime, mtime))
        return path

    def read(self, slot: str, name: str) -> str:
        with open(os.path.join(self.dirs[slot], name)) as fh:
            return fh.read()

    def stats(self, *events: Tuple[float, str]) -> None:
        with open(os.path.join(self.data, "stats.jsonl"), "a") as fh:
            for ts, exercise in events:
                fh.write(
                    json.dumps(
                        {
                            "ts": ts,
                            "tool": "py",
                            "exercise": exercise,
                            "ok": True,
                            "mode": "practice",
                        }
                    )
                    + "\n"
                )

    def stat_lines(self) -> List[float]:
        with open(os.path.join(self.data, "stats.jsonl")) as fh:
            return [json.loads(line)["ts"] for line in fh if line.strip()]

    def save_exam(self, level: int, when: float) -> None:
        class S(object):
            login, attempts, start_time = "alice", 1, when - 60
            passed: List[str] = []
            history: List[Any] = []
            level = 0

        S.level = level
        with mock.patch.object(
            session_store, "DATA_DIR", self.data
        ), mock.patch.object(time, "time", return_value=when):
            # save() only reads these attributes off the session
            session = cast(Session, S())
            session_store.save("py", session, random.Random(1), "py_inter")

    def clear_exam(self, when: float) -> None:
        with mock.patch.object(
            session_store, "DATA_DIR", self.data
        ), mock.patch.object(time, "time", return_value=when):
            session_store.clear("py")

    def saved_exam(self) -> Optional[Dict[str, Any]]:
        with mock.patch.object(session_store, "DATA_DIR", self.data):
            return session_store.load("py")


@unittest.skipUnless(HAVE_GIT, "git not installed")
class SyncTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.url = os.path.join(tmp.name, "remote.git")
        subprocess.run(["git", "init", "-q", "--bare", self.url], check=True)
        self.a = Device(tmp.name, "laptop")
        self.b = Device(tmp.name, "campus")

    def test_not_set_up(self) -> None:
        with self.assertRaises(sync.SyncError) as ctx:
            self.a.sync()
        self.assertIn("Settings (o)", str(ctx.exception))
        self.assertFalse(sync.is_configured(self.a.data))

    def test_solutions_and_history_travel_between_devices(self) -> None:
        self.a.write("rendu", PY, "A", 1000)
        self.a.write("c_rendu", "rotone/rotone.c", "int main(){}", 1000)
        self.a.stats((1, "py_inter"), (2, "py_inter"))
        pushed = self.a.setup(self.url)
        self.assertEqual(pushed.pushed["solutions"], 2)
        self.assertEqual(sync.remote_url(self.a.data), self.url)

        self.b.stats((3, "py_hidenp"))
        pulled = self.b.setup(self.url)
        self.assertEqual(pulled.pulled["solutions"], 2)
        self.assertEqual(self.b.read("rendu", PY), "A")
        self.assertEqual(
            self.b.read("c_rendu", "rotone/rotone.c"), "int main(){}"
        )
        self.assertEqual(self.b.stat_lines(), [1, 2, 3])

        self.a.sync()  # A gets B's attempt too
        self.assertEqual(self.a.stat_lines(), [1, 2, 3])
        again = self.a.sync()  # nothing left to move
        self.assertFalse(again.committed)
        self.assertEqual(
            sum(again.pulled.values()) + sum(again.pushed.values()), 0
        )

    def test_newer_edit_wins_and_the_older_one_is_backed_up(self) -> None:
        self.a.write("rendu", PY, "old", 1000)
        self.a.setup(self.url)
        self.b.setup(self.url)
        self.b.write("rendu", PY, "new on campus", 2000)
        self.b.sync()
        self.a.write("rendu", PY, "older edit on laptop", 1500)
        result = self.a.sync()
        self.assertEqual(self.a.read("rendu", PY), "new on campus")
        self.assertEqual(len(result.backups), 1)
        with open(result.backups[0]) as fh:
            self.assertEqual(fh.read(), "older edit on laptop")

    def test_a_local_edit_newer_than_the_repo_is_pushed(self) -> None:
        self.a.write("rendu", PY, "v1", 1000)
        self.a.setup(self.url)
        self.b.setup(self.url)
        self.a.write("rendu", PY, "v2", 3000)
        self.a.sync()
        self.b.sync()
        self.assertEqual(self.b.read("rendu", PY), "v2")

    def test_new_exam_archive_is_not_restored_by_sync(self) -> None:
        from examshell import examshell as sh, shell_common

        ex = sh.STANDARD_LEVELS[1][0]
        key = "%s/%s.py" % (ex, ex)
        path = self.a.write("rendu", key, "old exam solution", 1000)
        self.a.setup(self.url)
        self.b.setup(self.url)
        self.assertEqual(self.b.read("rendu", key), "old exam solution")
        # the real archive records "<exercise>/<file>" keys, which sync
        # carries to the other device as removals
        archive = shell_common.archive_exam_solutions(
            sh, sh.default_config(rendu=self.a.dirs["rendu"])
        )
        assert archive is not None
        self.a.sync()
        result = self.b.sync()
        self.a.sync()
        self.assertFalse(os.path.exists(path))
        self.assertFalse(
            os.path.exists(os.path.join(self.b.dirs["rendu"], key))
        )
        with open(os.path.join(archive, key)) as fh:
            self.assertEqual(fh.read(), "old exam solution")
        self.assertEqual(result.pulled["removals"], 1)
        with open(result.backups[0]) as fh:
            self.assertEqual(fh.read(), "old exam solution")
        # the archive itself never travels
        self.assertFalse(
            os.path.exists(os.path.join(self.b.dirs["rendu"], "archive"))
        )

    def test_archive_before_first_sync_is_still_remembered(self) -> None:
        self.b.write("rendu", PY, "old", 1000)
        self.b.setup(self.url)
        path = self.a.write("rendu", PY, "old", 1000)
        os.remove(path)
        sync.mark_removed(self.a.dirs["rendu"], [PY])
        self.a.setup(self.url)
        self.assertFalse(os.path.exists(path))

    def test_deleted_file_stays_deleted_and_can_be_created_again(self) -> None:
        path = self.a.write("rendu", PY, "old", 1000)
        self.a.setup(self.url)
        self.b.setup(self.url)
        os.remove(path)
        with mock.patch.object(time, "time", return_value=2000):
            self.a.sync()
        self.b.sync()
        self.assertFalse(os.path.exists(path))
        self.a.write("rendu", PY, "new attempt", 3000)
        self.a.sync()
        self.b.sync()
        self.assertEqual(self.b.read("rendu", PY), "new attempt")

    def test_edit_newer_than_removal_survives(self) -> None:
        path = self.a.write("rendu", PY, "old", 1000)
        self.a.setup(self.url)
        self.b.setup(self.url)
        os.remove(path)
        with mock.patch.object(time, "time", return_value=2000):
            self.a.sync()
        self.b.write("rendu", PY, "new offline edit", 3000)
        self.b.sync()
        self.a.sync()
        self.assertEqual(self.a.read("rendu", PY), "new offline edit")

    def test_failed_push_keeps_pending_removal_for_retry(self) -> None:
        path = self.a.write("rendu", PY, "old", 1000)
        self.a.setup(self.url)
        os.remove(path)
        real_git = sync._git

        def offline_push(
            repo: str, *args: str, check: bool = True
        ) -> subprocess.CompletedProcess[str]:
            if args[0] == "push":
                raise sync.SyncError("offline")
            return real_git(repo, *args, check=check)

        with mock.patch.object(sync, "_git", side_effect=offline_push):
            with self.assertRaises(sync.SyncError):
                self.a.sync()
        self.a.sync()
        self.b.setup(self.url)
        self.assertFalse(os.path.exists(path))
        self.assertFalse(
            os.path.exists(os.path.join(self.b.dirs["rendu"], PY))
        )

    def test_new_solution_folder_is_not_treated_as_deletion(self) -> None:
        self.a.write("rendu", PY, "old", 1000)
        self.a.setup(self.url)
        self.a.dirs["rendu"] += "-new"
        self.a.sync()
        self.assertEqual(self.a.read("rendu", PY), "old")

    def remote_commit(
        self, files: Dict[str, str], manifest: Dict[str, Any]
    ) -> None:
        """Write `files` (repo paths) and the manifest straight into the
        remote — what an older ExamShell or a tampered repo leaves."""
        work = os.path.join(os.path.dirname(self.url), "hand")
        shutil.rmtree(work, ignore_errors=True)
        subprocess.run(
            ["git", "clone", "-q", "-b", sync.BRANCH, self.url, work],
            check=True,
        )
        git = ["git", "-C", work]
        for rel, text in files.items():
            path = os.path.join(work, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as fh:
                fh.write(text)
        with open(os.path.join(work, sync.MANIFEST), "w") as fh:
            json.dump(manifest, fh)
        ident = ["-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(git + ["add", "-A"], check=True)
        subprocess.run(
            git + ident + ["commit", "-q", "-m", "by hand"], check=True
        )
        subprocess.run(
            git + ["push", "-q", "origin", "HEAD:" + sync.BRANCH],
            check=True,
        )

    def repo_files(self, device: Device) -> List[str]:
        """Every file under the device's working copy of solutions/."""
        root = os.path.join(sync.repo_dir(device.data), "solutions")
        return sorted(
            os.path.relpath(os.path.join(d, f), root).replace(os.sep, "/")
            for d, _dirs, files in os.walk(root)
            for f in files
        )

    def test_nested_solution_round_trips(self) -> None:
        self.a.write("rendu", PY, "py", 1000)
        self.a.write("c_rendu", "sort_list/sort_list.c", "c", 1000)
        self.a.write("c_rendu", "sort_list/list.h", "h", 1000)
        self.a.setup(self.url)
        self.assertEqual(
            self.repo_files(self.a),
            [
                "c_rendu/sort_list/list.h",
                "c_rendu/sort_list/sort_list.c",
                "rendu/" + PY,
            ],
        )
        with open(
            os.path.join(sync.repo_dir(self.a.data), sync.MANIFEST)
        ) as fh:
            keys = sorted(json.load(fh)["solutions"])
        self.assertEqual(
            keys,
            [
                "c_rendu/sort_list/list.h",
                "c_rendu/sort_list/sort_list.c",
                "rendu/" + PY,
            ],
        )
        self.b.setup(self.url)
        self.assertEqual(self.b.read("c_rendu", "sort_list/list.h"), "h")
        self.assertEqual(self.b.read("c_rendu", "sort_list/sort_list.c"), "c")
        # an older local copy is backed up under its folder
        self.b.write("rendu", PY, "newer on campus", 3000)
        self.b.sync()
        result = self.a.sync()
        self.assertEqual(self.a.read("rendu", PY), "newer on campus")
        self.assertEqual(len(result.backups), 1)
        self.assertTrue(
            result.backups[0].endswith(
                os.path.join("rendu", "py_inter", "py_inter.py")
            ),
            result.backups[0],
        )
        with open(result.backups[0]) as fh:
            self.assertEqual(fh.read(), "py")

    def test_flat_remote_entry_is_migrated(self) -> None:
        self.a.setup(self.url)
        self.remote_commit(
            {
                "solutions/rendu/py_inter.py": "flat from an old device",
                "solutions/rendu/py_anagram.py": "flat, folder exists",
                "solutions/rendu/py_anagram/py_anagram.py": "folder",
                "solutions/rendu/test.py": "not an exercise",
                "solutions/c_rendu/sort_list.c": '#include "list.h"\n',
                "solutions/c_rendu/list.h": "struct s_list;\n",
                "solutions/c_rendu/main.c": "int main(void){}\n",
            },
            {
                "solutions": {
                    "rendu/py_inter.py": 1000,
                    "rendu/py_anagram.py": 1000,
                    "rendu/py_anagram/py_anagram.py": 2000,
                    "rendu/test.py": 1000,
                    "c_rendu/sort_list.c": 1000,
                    "c_rendu/list.h": 1000,
                    "c_rendu/main.c": 1000,
                },
                "removed": {},
            },
        )
        result = self.b.setup(self.url)
        self.assertEqual(self.b.read("rendu", PY), "flat from an old device")
        self.assertEqual(
            self.b.read("rendu", "py_anagram/py_anagram.py"), "folder"
        )
        self.assertEqual(
            self.b.read("c_rendu", "sort_list/sort_list.c"),
            '#include "list.h"\n',
        )
        self.assertEqual(
            self.b.read("c_rendu", "sort_list/list.h"), "struct s_list;\n"
        )
        # nothing flat comes down, and unknown files get no folder
        for slot, name in (
            ("rendu", "py_inter.py"),
            ("rendu", "py_anagram.py"),
            ("rendu", "test.py"),
            ("rendu", "test"),
            ("c_rendu", "sort_list.c"),
            ("c_rendu", "list.h"),
            ("c_rendu", "main.c"),
            ("c_rendu", "main"),
        ):
            self.assertFalse(
                os.path.exists(os.path.join(self.b.dirs[slot], name)), name
            )
        self.assertEqual(
            self.repo_files(self.b),
            [
                "c_rendu/list.h",  # left alone: never delete remote data
                "c_rendu/main.c",  # not an exercise: left alone
                "c_rendu/sort_list/list.h",
                "c_rendu/sort_list/sort_list.c",
                "rendu/py_anagram.py",  # the folder form was there already
                "rendu/py_anagram/py_anagram.py",
                "rendu/py_inter/py_inter.py",
                "rendu/test.py",  # not an exercise: left alone
            ],
        )
        with open(
            os.path.join(sync.repo_dir(self.b.data), sync.MANIFEST)
        ) as fh:
            mtimes = json.load(fh)["solutions"]
        self.assertEqual(mtimes["rendu/py_inter/py_inter.py"], 1000)
        self.assertNotIn("rendu/py_inter.py", mtimes)
        # the flat copy beside its folder version is a reported conflict
        self.assertEqual(result.conflicts, ["rendu/py_anagram.py"])
        self.assertIn(
            "1 old flat copy left in the repo: rendu/py_anagram.py — "
            "update ExamShell on every device",
            result.summary(),
        )

    def test_without_exercise_files_nothing_flat_is_moved(self) -> None:
        self.a.setup(self.url)
        self.remote_commit(
            {"solutions/rendu/py_inter.py": "flat"},
            {"solutions": {"rendu/py_inter.py": 1000}, "removed": {}},
        )
        # a caller that names no exercises: no flat file is guessed at
        sync.setup(self.url, self.b.data, self.b.dirs, device="campus")
        self.assertEqual(self.repo_files(self.b), ["rendu/py_inter.py"])
        self.assertFalse(
            os.path.exists(os.path.join(self.b.dirs["rendu"], "py_inter"))
        )

    def test_sync_exercise_files_covers_both_testers(self) -> None:
        self.assertIn("py_inter.py", KNOWN["rendu"])
        self.assertIn("sort_list.c", KNOWN["c_rendu"])
        self.assertNotIn("main.c", KNOWN["c_rendu"])

    def test_flat_removal_follows_into_the_folder(self) -> None:
        # an older device archived its flat files at T = 5000
        self.a.setup(self.url)
        self.remote_commit(
            {},
            {
                "solutions": {},
                "removed": {
                    "rendu/py_inter.py": 5000,
                    "rendu/py_anagram.py": 5000,
                },
            },
        )
        older = self.b.write("rendu", PY, "old exam solution", 1000)
        newer = self.b.write(
            "rendu", "py_anagram/py_anagram.py", "edited after", 6000
        )
        result = self.b.setup(self.url)
        self.assertFalse(os.path.exists(older))
        self.assertEqual(result.pulled["removals"], 1)
        self.assertEqual(len(result.backups), 1)
        with open(result.backups[0]) as fh:
            self.assertEqual(fh.read(), "old exam solution")
        with open(newer) as fh:  # newer than the removal: survives
            self.assertEqual(fh.read(), "edited after")
        self.a.sync()
        self.assertEqual(
            self.a.read("rendu", "py_anagram/py_anagram.py"), "edited after"
        )
        self.assertFalse(
            os.path.exists(os.path.join(self.a.dirs["rendu"], PY))
        )

    def test_symlinked_remote_folder_is_not_followed(self) -> None:
        outside = os.path.join(os.path.dirname(self.url), "outside")
        os.makedirs(outside)
        self.a.setup(self.url)
        work = os.path.join(os.path.dirname(self.url), "hand")
        subprocess.run(
            ["git", "clone", "-q", "-b", sync.BRANCH, self.url, work],
            check=True,
        )
        os.makedirs(os.path.join(work, "solutions", "rendu"))
        os.symlink(
            outside, os.path.join(work, "solutions", "rendu", "py_inter")
        )
        git = ["git", "-C", work, "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(git + ["add", "-A"], check=True)
        subprocess.run(git + ["commit", "-q", "-m", "link"], check=True)
        subprocess.run(git + ["push", "-q", "origin", "HEAD"], check=True)
        self.b.write("rendu", PY, "mine", 1000)
        self.b.setup(self.url)
        self.assertEqual(os.listdir(outside), [])
        self.assertEqual(self.b.read("rendu", PY), "mine")

    def test_remote_traversal_is_skipped(self) -> None:
        outside = os.path.join(os.path.dirname(self.url), "outside.py")
        with open(outside, "w") as fh:
            fh.write("not a solution of ours")
        self.a.setup(self.url)
        self.remote_commit(
            {
                "solutions/rendu/.hidden/x.py": "hidden",
                "solutions/rendu/py_inter/.x.py": "hidden file",
                "solutions/rendu/archive/py_inter/py_inter.py": "archived",
                "solutions/rendu/py_inter/sub/deep.py": "too deep",
                "solutions/x.py": "not in a slot",
            },
            {
                "solutions": {},
                "removed": {
                    "rendu/../../outside.py": 9e9,
                    "rendu/py_inter/../../x.py": 9e9,
                },
            },
        )
        self.b.write("rendu", "py_inter/sub/mine.py", "mine", 1000)
        os.makedirs(self.b.dirs["rendu"], exist_ok=True)
        with open(
            os.path.join(self.b.dirs["rendu"], sync.SOLUTION_STATE), "w"
        ) as fh:
            json.dump(
                {
                    "seen": ["../outside.py"],
                    "removed": {"../../outside.py": 9e9, "a/../b.py": 9e9},
                },
                fh,
            )
        result = self.b.setup(self.url)
        found = sorted(
            os.path.relpath(os.path.join(d, f), self.b.dirs["rendu"])
            for d, _dirs, files in os.walk(self.b.dirs["rendu"])
            for f in files
        )
        self.assertEqual(
            found,
            [sync.SOLUTION_STATE, os.path.join("py_inter", "sub", "mine.py")],
        )
        self.assertTrue(os.path.isfile(outside))
        self.assertEqual(result.pulled["solutions"], 0)
        self.assertEqual(result.pulled["removals"], 0)
        self.assertEqual(result.pushed["removals"], 0)

    def test_archive_folder_is_not_synced(self) -> None:
        self.a.write("rendu", "archive/py_inter/py_inter.py", "old", 1000)
        self.a.write("rendu", "archive/x.py", "old", 1000)
        self.a.write("rendu", ".git/x.py", "old", 1000)
        self.a.write("rendu", PY, "current", 1000)
        self.a.setup(self.url)
        self.assertEqual(self.repo_files(self.a), ["rendu/" + PY])
        self.b.setup(self.url)
        self.assertFalse(
            os.path.exists(os.path.join(self.b.dirs["rendu"], "archive"))
        )

    def test_migrate_then_sync_records_no_removal(self) -> None:
        from examshell import examshell as sh, shell_common

        # what an older ExamShell left: flat files, flat state, flat repo
        self.a.setup(self.url)
        self.a.write("rendu", "py_inter.py", "A", 1000)
        with open(
            os.path.join(self.a.dirs["rendu"], sync.SOLUTION_STATE), "w"
        ) as fh:
            json.dump({"seen": ["py_inter.py"], "removed": {}}, fh)
        self.remote_commit(
            {"solutions/rendu/py_inter.py": "A"},
            {"solutions": {"rendu/py_inter.py": 1000}, "removed": {}},
        )
        notice = shell_common.migrate_layout(
            sh, sh.default_config(rendu=self.a.dirs["rendu"])
        )
        self.assertIsNotNone(notice)
        result = self.a.sync()
        self.assertEqual(result.pushed["removals"], 0)
        self.assertEqual(result.pulled["removals"], 0)
        self.assertEqual(result.backups, [])
        self.assertEqual(self.a.read("rendu", PY), "A")
        self.assertEqual(self.repo_files(self.a), ["rendu/" + PY])
        self.b.setup(self.url)
        self.assertEqual(self.b.read("rendu", PY), "A")

    def test_legacy_flat_state_key_is_not_a_removal(self) -> None:
        self.b.write("rendu", PY, "B", 1000)
        self.b.setup(self.url)
        os.makedirs(self.a.dirs["rendu"])
        with open(
            os.path.join(self.a.dirs["rendu"], sync.SOLUTION_STATE), "w"
        ) as fh:
            json.dump(
                {
                    "seen": ["py_inter.py"],
                    "removed": {"py_union.py": 9e9},
                },
                fh,
            )
        result = self.a.setup(self.url)
        self.assertEqual(result.pushed["removals"], 0)
        self.assertEqual(self.a.read("rendu", PY), "B")
        self.b.sync()
        self.assertEqual(self.b.read("rendu", PY), "B")

    def pending_flat_removal(self, state: Dict[str, Any]) -> None:
        """An older ExamShell pushed flat py_inter.py at T = 1000; the
        file has gone from rendu/ since (`state` records how) without a
        sync. Updating migrates, then syncs: the removal must reach the
        repo, and the repo's copy must not come back."""
        from examshell import examshell as sh

        self.a.setup(self.url)
        self.remote_commit(
            {"solutions/rendu/py_inter.py": "old exam solution"},
            {"solutions": {"rendu/py_inter.py": 1000}, "removed": {}},
        )
        os.makedirs(self.a.dirs["rendu"], exist_ok=True)
        with open(
            os.path.join(self.a.dirs["rendu"], sync.SOLUTION_STATE), "w"
        ) as fh:
            json.dump(state, fh)
        shell_common.migrate_layout(
            sh, sh.default_config(rendu=self.a.dirs["rendu"])
        )
        result = self.a.sync()
        self.assertEqual(result.pushed["removals"], 1)
        self.assertEqual(result.pulled["solutions"], 0)
        self.assertFalse(
            os.path.exists(os.path.join(self.a.dirs["rendu"], "py_inter"))
        )
        self.assertNotIn("rendu/" + PY, self.repo_files(self.a))
        self.assertNotIn("rendu/py_inter.py", self.repo_files(self.a))
        self.b.setup(self.url)
        self.assertFalse(
            os.path.exists(os.path.join(self.b.dirs["rendu"], PY))
        )

    def test_flat_archive_pending_at_update_reaches_the_repo(self) -> None:
        # archive_exam_solutions already moved the file and marked it
        self.pending_flat_removal(
            {"seen": [], "removed": {"py_inter.py": 5000}}
        )

    def test_flat_file_deleted_before_update_reaches_the_repo(self) -> None:
        # deleted by hand: only `seen` still names it
        self.pending_flat_removal({"seen": ["py_inter.py"], "removed": {}})

    def test_paused_exam_resumes_on_the_other_device_and_stays_finished(
        self,
    ) -> None:
        self.a.save_exam(level=3, when=5000)
        self.a.setup(self.url)
        self.b.setup(self.url)
        saved = self.b.saved_exam()
        assert saved is not None
        self.assertEqual(saved["level"], 3)

        self.b.clear_exam(when=6000)  # finished it on campus
        self.b.sync()
        self.a.sync()
        self.assertIsNone(
            self.a.saved_exam()
        )  # not resurrected from the laptop

        self.a.save_exam(level=1, when=7000)  # a new exam later wins again
        self.a.sync()
        self.b.sync()
        saved = self.b.saved_exam()
        assert saved is not None
        self.assertEqual(saved["level"], 1)

    def test_reports_are_merged(self) -> None:
        for device, name in ((self.a, "py_1.md"), (self.b, "c_2.md")):
            os.makedirs(os.path.join(device.data, "reports"))
            with open(os.path.join(device.data, "reports", name), "w") as fh:
                fh.write("# report")
        self.a.setup(self.url)
        self.b.setup(self.url)
        self.a.sync()
        for device in (self.a, self.b):
            self.assertEqual(
                sorted(os.listdir(os.path.join(device.data, "reports"))),
                ["c_2.md", "py_1.md"],
            )

    def test_config_stays_per_device(self) -> None:
        with open(os.path.join(self.a.data, "config.json"), "w") as fh:
            fh.write('{"cc": "clang"}')
        self.a.setup(self.url)
        self.b.setup(self.url)
        self.assertFalse(
            os.path.exists(os.path.join(self.b.data, "config.json"))
        )

    def test_bad_remote_is_a_clear_error(self) -> None:
        with self.assertRaises(sync.SyncError):
            self.a.setup(
                os.path.join(os.path.dirname(self.url), "does-not-exist.git")
            )


@unittest.skipUnless(HAVE_GIT, "git not installed")
class StartupMigrationTests(unittest.TestCase):
    """The first `make` after updating: this device pushed flat files with
    an older ExamShell, and both testers' folders still hold them. Every
    folder sync carries must be migrated before sync runs — else sync
    pulls the repo's (unfolded) copy into the folder first and the flat
    file stays behind as a conflict."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.url = os.path.join(tmp.name, "remote.git")
        subprocess.run(["git", "init", "-q", "--bare", self.url], check=True)
        # the working directory holds rendu/ and c_rendu/, like `make`
        work = os.path.join(tmp.name, "work")
        os.makedirs(work)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(work)
        self.data = os.path.join(tmp.name, "home")
        os.makedirs(self.data)
        from examshell import settings, stats

        for module, name, value in (
            (settings, "DATA_DIR", self.data),
            (settings, "CONFIG_PATH", os.path.join(self.data, "config.json")),
            (stats, "DATA_DIR", self.data),
            (stats, "STATS_PATH", os.path.join(self.data, "stats.jsonl")),
            (session_store, "DATA_DIR", self.data),
        ):
            patcher = mock.patch.object(module, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        with open(os.path.join(self.data, "config.json"), "w") as fh:
            json.dump({"auto_sync": True}, fh)
        self.dirs = {"rendu": "rendu", "c_rendu": "c_rendu"}
        sync.setup(self.url, self.data, self.dirs, exercise_files=KNOWN)

    def old_push(self, slot: str, name: str) -> None:
        """What the older ExamShell on this device pushed: a flat file in
        the repo (old content) and a flat key in the local sync state; the
        local flat copy has newer, unpushed work."""
        hand = os.path.join(os.path.dirname(self.url), "hand")
        subprocess.run(
            ["git", "clone", "-q", "-b", sync.BRANCH, self.url, hand],
            check=True,
        )
        rel = "solutions/%s/%s" % (slot, name)
        os.makedirs(os.path.dirname(os.path.join(hand, rel)))
        with open(os.path.join(hand, rel), "w") as fh:
            fh.write("/* old */")
        with open(os.path.join(hand, sync.MANIFEST)) as fh:
            manifest = json.load(fh)
        manifest.setdefault("solutions", {})[slot + "/" + name] = 1000
        with open(os.path.join(hand, sync.MANIFEST), "w") as fh:
            json.dump(manifest, fh)
        git = ["git", "-C", hand, "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(git + ["add", "-A"], check=True)
        subprocess.run(git + ["commit", "-q", "-m", "old"], check=True)
        subprocess.run(
            git + ["push", "-q", "origin", "HEAD:" + sync.BRANCH], check=True
        )
        local = os.path.join(self.dirs[slot], name)
        with open(local, "w") as fh:
            fh.write("/* newest local work */")
        os.utime(local, (2000, 2000))
        with open(
            os.path.join(self.dirs[slot], sync.SOLUTION_STATE), "w"
        ) as fh:
            json.dump({"seen": [name], "removed": {}}, fh)

    def assert_migrated(self, slot: str, ex: str, ext: str) -> None:
        folder = self.dirs[slot]
        self.assertFalse(os.path.exists(os.path.join(folder, ex + ext)))
        with open(os.path.join(folder, ex, ex + ext)) as fh:
            self.assertEqual(fh.read(), "/* newest local work */")
        with open(
            os.path.join(
                sync.repo_dir(self.data), "solutions", slot, ex, ex + ext
            )
        ) as fh:
            self.assertEqual(fh.read(), "/* newest local work */")

    def run_main(self, main: Any, argv: List[str]) -> None:
        import contextlib
        import io

        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(argv), 0)

    def test_python_start_migrates_c_rendu_before_auto_sync(self) -> None:
        from examshell import examshell as py_shell

        self.old_push("c_rendu", "ft_strlen.c")
        with mock.patch.object(py_shell, "run_interactive", return_value=0):
            self.run_main(py_shell.main, ["--no-rich", "--no-color"])
        self.assert_migrated("c_rendu", "ft_strlen", ".c")

    def test_c_start_migrates_rendu_before_auto_sync(self) -> None:
        from c_exam import examshell as c_shell

        self.old_push("rendu", "py_inter.py")
        with mock.patch.object(
            c_shell, "run_interactive", return_value=0
        ), mock.patch.object(shutil, "which", return_value="/bin/cc"):
            self.run_main(c_shell.main, ["--no-rich", "--no-color"])
        self.assert_migrated("rendu", "py_inter", ".py")

    def test_sync_flag_migrates_the_other_folder_first(self) -> None:
        from examshell import examshell as py_shell

        self.old_push("c_rendu", "ft_strlen.c")
        self.run_main(py_shell.main, ["--sync", "--no-rich", "--no-color"])
        self.assert_migrated("c_rendu", "ft_strlen", ".c")


class DataDirTests(unittest.TestCase):
    def test_examshell_home_moves_the_data_dir(self) -> None:
        target = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, target)
        out = subprocess.run(
            [
                sys.executable,
                "-c",
                "from examshell import settings, stats; "
                "print(settings.DATA_DIR); print(stats.STATS_PATH)",
            ],
            env=dict(os.environ, EXAMSHELL_HOME=target),
            stdout=subprocess.PIPE,
            universal_newlines=True,
            check=True,
            cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        ).stdout.split()
        self.assertEqual(out, [target, os.path.join(target, "stats.jsonl")])


class ClearTombstoneTests(unittest.TestCase):
    def test_clear_leaves_a_tombstone_that_load_ignores(self) -> None:
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        device = Device(tmp, "x")
        device.save_exam(level=2, when=time.time())
        device.clear_exam(when=time.time())
        self.assertIsNone(device.saved_exam())
        with open(os.path.join(device.data, "saved_exam_py.json")) as fh:
            self.assertIn("cleared_at", json.load(fh))


if __name__ == "__main__":
    unittest.main()
