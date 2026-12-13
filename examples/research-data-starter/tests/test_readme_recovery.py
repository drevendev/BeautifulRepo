"""Check the documented one-field correction and its positive control."""
import csv
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

EXAMPLE = Path(__file__).resolve().parents[1]


class ReadmeRecoveryTests(unittest.TestCase):
    def test_documented_single_field_correction(self):
        invalid = EXAMPLE / "data" / "duplicate-key.csv"
        corrected = EXAMPLE / "data" / "corrected-key.csv"
        before = {path: path.read_bytes() for path in (invalid, corrected)}
        with invalid.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.reader(handle, strict=True))
        with corrected.open(encoding="utf-8", newline="") as handle:
            fixed = list(csv.reader(handle, strict=True))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[1][:2], rows[-1][:2])
        self.assertNotEqual(rows[1][2], rows[-1][2])
        self.assertEqual(rows[-1], ["2026-01-01", "A", "15"])
        self.assertEqual(fixed, [*rows[:-1], ["2026-01-02", "A", "15"]])

        readme = (EXAMPLE / "README.md").read_text(encoding="utf-8")
        heading = "## Try a documented correction\n"
        self.assertEqual(readme.count(heading), 1)
        section = readme.split(heading, 1)[1].split("\n## ", 1)[0]
        commands = re.findall(r"(?ms)^```bash\n(.*?)\n```$", section)
        outputs = re.findall(r"(?ms)^```json\n(.*?)\n```$", section)
        self.assertEqual(commands, ["python analysis.py --input data/corrected-key.csv"])
        self.assertEqual(len(outputs), 1)
        expected = {"grand_total": 34, "rows": 3, "totals": {"A": 27, "B": 7}}
        self.assertEqual(json.loads(outputs[0]), expected)
        self.assertIn("exit code **0**, empty stderr", section)
        result = subprocess.run(
            [sys.executable, "analysis.py", "--input", "data/corrected-key.csv"],
            cwd=EXAMPLE, capture_output=True, text=True, check=False, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout), expected)
        for path, raw in before.items():
            self.assertEqual(path.read_bytes(), raw)
