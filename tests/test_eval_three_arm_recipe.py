"""Exercise the documented no-model fixture parity comparison with real snapshots."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "agent_eval_snapshot.py"
GUIDE = ROOT / "evals" / "three-arm-comparison.md"


class ThreeArmRecipeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.lab = Path(temp.name).resolve()
        self.evaluator = self.lab / "evaluator"
        self.evaluator.mkdir()
        self.source = self.lab / "source"
        self.source.mkdir()
        (self.source / "README.md").write_bytes(b"# Same README\n")
        (self.source / "docs").mkdir()
        (self.source / "docs" / "installation.md").write_bytes(b"Install instructions\n")
        self.b = self.lab / "arm-b"
        self.c = self.lab / "arm-c"
        for target in (self.b, self.c):
            shutil.copytree(self.source, target)
        match = re.search(
            r"python -I - \"\$LAB/evaluator\" <<'PY'\n(.*?)\nPY\n",
            GUIDE.read_text(encoding="utf-8"), flags=re.DOTALL,
        )
        self.assertIsNotNone(match, "documented comparator missing")
        self.comparator = match.group(1)

    def capture(self):
        for target, name in ((self.source, "source.json"), (self.b, "before-b.json"),
                             (self.c, "before-c.json")):
            result = subprocess.run(
                [sys.executable, "-I", str(TOOL), "capture", str(target),
                 "--baseline", str(self.evaluator / name)],
                capture_output=True, text=True, timeout=30, check=False,
            )
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def compare(self, expected):
        result = subprocess.run(
            [sys.executable, "-I", "-", str(self.evaluator)],
            input=self.comparator, capture_output=True, text=True,
            timeout=30, check=False,
        )
        self.assertEqual(expected, result.returncode, result.stdout + result.stderr)
        self.assertEqual(expected == 0, "MATCH:" in result.stdout)

    def test_equal_fresh_copies_match(self):
        self.capture()
        self.compare(0)

    def test_same_readme_but_different_nested_file_stops(self):
        (self.c / "docs" / "installation.md").write_bytes(b"Changed\n")
        self.assertEqual((self.b / "README.md").read_bytes(),
                         (self.c / "README.md").read_bytes())
        self.capture()
        self.compare(1)

    def test_both_arms_equal_but_different_from_source_stops(self):
        for target in (self.b, self.c):
            (target / "docs" / "installation.md").unlink()
        self.capture()
        self.compare(1)

    def test_extra_empty_directory_stops(self):
        (self.b / "extra").mkdir()
        self.capture()
        self.compare(1)

    def test_missing_receipt_is_inconclusive(self):
        self.capture()
        (self.evaluator / "before-c.json").unlink()
        self.compare(2)
