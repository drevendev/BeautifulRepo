"""Tests for the aggregate standalone-skill generator entry point."""
import importlib.util
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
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


    def test_real_generators_detect_shared_drift_and_repair_in_disposable_tree(self):
        # Exercise the actual subprocess boundary without modifying this checkout.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            scripts = root / "scripts"
            scripts.mkdir()
            wrapper = scripts / "sync_standalone_skills.py"
            shutil.copyfile(ROOT / "scripts" / wrapper.name, wrapper)
            shared = "guides/agent-safety.md"
            copies = []
            for name in sync_skills.GENERATORS:
                source = ROOT / "scripts" / name
                shutil.copyfile(source, scripts / name)
                generator = runpy.run_path(str(source))
                self.assertIn(shared, generator["FILES"])
                bundle = generator["BUNDLE"].relative_to(ROOT)
                copies.append(bundle / shared)
                for path in generator["FILES"]:
                    fixture = root / path
                    fixture.parent.mkdir(parents=True, exist_ok=True)
                    fixture.write_bytes(b"synthetic original\n")

            def invoke(*args):
                return subprocess.run(
                    [sys.executable, "-I", str(wrapper), *args],
                    cwd=root, capture_output=True, text=True, timeout=60, check=False,
                )

            def snapshot():
                return {p.relative_to(root): p.read_bytes()
                        for p in (root / "skills").rglob("*") if p.is_file()}

            initial = invoke("--write")
            self.assertEqual(initial.returncode, 0, initial.stdout + initial.stderr)
            before = snapshot()
            self.assertEqual(len(set(copies)), 4)
            for path in copies:
                self.assertEqual(before[path], b"synthetic original\n")

            (root / shared).write_bytes(b"synthetic revision\n")
            stale = invoke()
            self.assertEqual(stale.returncode, 1, stale.stdout + stale.stderr)
            self.assertEqual(stale.stderr.count(f"missing/stale bundle: {shared}"), 4)
            for name in sync_skills.GENERATORS:
                self.assertIn(f"{name} (exit 1)", stale.stderr)
            self.assertEqual(snapshot(), before)

            repaired = invoke("--write")
            self.assertEqual(repaired.returncode, 0, repaired.stdout + repaired.stderr)
            expected = dict(before)
            for path in copies:
                expected[path] = b"synthetic revision\n"
            self.assertEqual(snapshot(), expected)
            clean = invoke()
            self.assertEqual(clean.returncode, 0, clean.stdout + clean.stderr)
            self.assertEqual(snapshot(), expected)


if __name__ == "__main__":
    unittest.main()
