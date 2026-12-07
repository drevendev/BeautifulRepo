"""Tests for the aggregate standalone-skill generator entry point."""
import importlib.util
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("sync_skills", ROOT / "scripts" / "sync_standalone_skills.py")
sync_skills = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sync_skills)


class SyncSkillsTests(unittest.TestCase):
    def test_inventory_covers_every_individual_generator(self):
        found = {p.name for p in (ROOT / "scripts").glob("sync_standalone_*.py")}
        found.remove("sync_standalone_skills.py")
        self.assertEqual(set(sync_skills.GENERATORS), found)
        self.assertEqual(len(sync_skills.GENERATORS), len(found))

    @mock.patch.object(sync_skills.subprocess, "run")
    def test_default_checks_all_without_writes(self, run):
        run.return_value = subprocess.CompletedProcess([], 0)
        self.assertEqual(sync_skills.main([]), 0)
        self.assertEqual(run.call_args_list, [
            mock.call([sys.executable, "-I", str(ROOT / "scripts" / name)], cwd=ROOT, check=False)
            for name in sync_skills.GENERATORS
        ])

    @mock.patch.object(sync_skills.subprocess, "run")
    def test_explicit_write_reaches_all_generators(self, run):
        run.return_value = subprocess.CompletedProcess([], 0)
        self.assertEqual(sync_skills.main(["--write"]), 0)
        self.assertEqual(run.call_args_list, [
            mock.call([sys.executable, "-I", str(ROOT / "scripts" / name), "--write"], cwd=ROOT, check=False)
            for name in sync_skills.GENERATORS
        ])

    @mock.patch.object(sync_skills.subprocess, "run")
    def test_failures_do_not_skip_remaining_bundles(self, run):
        run.side_effect = [
            subprocess.CompletedProcess([], 1), OSError("cannot launch"),
            subprocess.CompletedProcess([], 0), subprocess.CompletedProcess([], 3),
        ]
        self.assertEqual(sync_skills.main([]), 1)
        self.assertEqual(run.call_count, 4)


if __name__ == "__main__":
    unittest.main()
