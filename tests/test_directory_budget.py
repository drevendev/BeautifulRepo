import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOL = Path(__file__).resolve().parents[1] / "tools/media_budget.py"


class DirectoryBudgetTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    def put(self, path, size):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(b"x" * size)

    def run_cli(self, *args, root=None, json_output=True):
        return subprocess.run(
            [sys.executable, "-I", str(TOOL), "--root", str(root or self.root),
             *(["--format", "json"] if json_output else []), *args],
            capture_output=True, text=True, check=False,
        )

    def test_opt_in_and_exact_threshold(self):
        self.put("assets/a.png", 512)
        self.put("assets/nested/b.svg", 512)
        self.put("docs/a.png", 100)
        self.put("cover.png", 20)
        baseline = self.run_cli("--group-by-directory")
        result = self.run_cli("--max-directory-kib", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data.pop("max_directory_bytes"), 1024)
        self.assertEqual(data, json.loads(baseline.stdout))
        self.assertNotIn("max_directory_bytes", json.loads(self.run_cli().stdout))

    def test_multiple_groups_and_other_budgets_are_independent(self):
        for path, size in (("cover.png", 1100), ("assets/a.png", 700),
                           ("assets/nested/b.svg", 500), ("docs/a.png", 100)):
            self.put(path, size)
        result = self.run_cli("--max-directory-kib", "1", "--max-file-kib", "1",
                              "--max-total-kib", "2", "--largest", "0")
        self.assertEqual(result.returncode, 1, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["largest"], [])
        self.assertEqual(data["findings"], [
            {"rule": "directory_budget", "path": ".", "bytes": 1100},
            {"rule": "directory_budget", "path": "assets", "bytes": 1200},
            {"rule": "file_budget", "path": "cover.png", "bytes": 1100},
            {"rule": "total_budget", "path": "", "bytes": 2400},
        ])
        text = self.run_cli("--max-directory-kib", "1", json_output=False)
        self.assertEqual(text.returncode, 1, text.stderr)
        self.assertIn("directory_budget 'assets': 1200 bytes", text.stdout)
        self.assertIn("directory: 'assets'", text.stdout)

    def test_incomplete_retains_partial_findings(self):
        self.put("assets/a.png", 1200)
        try:
            (self.root / "alias.png").symlink_to(self.root / "assets/a.png")
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        result = self.run_cli("--max-directory-kib", "1")
        self.assertEqual(result.returncode, 2, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["status"], "incomplete")
        self.assertEqual(data["findings"], [
            {"rule": "directory_budget", "path": "assets", "bytes": 1200},
        ])
        self.assertEqual(data["by_directory"], [
            {"directory": "assets", "files": 1, "bytes": 1200},
        ])

    def test_missing_root_and_invalid_threshold(self):
        result = self.run_cli("--max-directory-kib", "1", root=self.root / "missing")
        self.assertEqual(result.returncode, 2, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["by_directory"], [])
        self.assertEqual(data["max_directory_bytes"], 1024)
        for value in ("0", "-1", "1000001", "1.5"):
            with self.subTest(value=value):
                result = self.run_cli("--max-directory-kib", value)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn("budget must", result.stderr)


if __name__ == "__main__":
    unittest.main()
