"""Exercise the documented rejected-input route without executing Markdown."""
from pathlib import Path
import re
import subprocess
import sys
import unittest

EXAMPLE = Path(__file__).resolve().parents[1]


class ReadmeFailureTests(unittest.TestCase):
    def test_documented_duplicate_key_failure(self):
        readme = (EXAMPLE / "README.md").read_text(encoding="utf-8")
        heading = "## Try a known failure\n"
        self.assertEqual(readme.count(heading), 1)
        section = readme.split(heading, 1)[1].split("\n## ", 1)[0]
        commands = re.findall(r"(?ms)^```bash\n(.*?)\n```$", section)
        outputs = re.findall(r"(?ms)^```text\n(.*?)\n```$", section)
        self.assertEqual(commands, ["python analysis.py --input data/duplicate-key.csv"])
        self.assertEqual(len(outputs), 1)
        self.assertIn("Expected exit code: **1**; stdout is empty.", section)
        fixture = EXAMPLE / "data" / "duplicate-key.csv"
        before = fixture.read_bytes()
        result = subprocess.run(
            [sys.executable, "analysis.py", "--input", "data/duplicate-key.csv"],
            cwd=EXAMPLE, capture_output=True, text=True, check=False, timeout=15,
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, outputs[0] + "\n")
        self.assertEqual(fixture.read_bytes(), before)
