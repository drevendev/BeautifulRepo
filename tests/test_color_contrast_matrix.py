"""Exercise the opt-in numeric contrast threshold matrix through the CLI."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "tools/color_contrast.py"


class ContrastMatrixTests(unittest.TestCase):
    @staticmethod
    def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-I", str(TOOL), *args],
            capture_output=True, text=True, check=False,
        )

    def test_single_pair_reports_all_four_thresholds(self):
        run = self.run_cli("#777777", "#ffffff", "--all-thresholds", "--format", "json")
        self.assertEqual(run.returncode, 1)
        report = json.loads(run.stdout)
        self.assertFalse(report["passes"])
        pair, = report["pairs"]
        self.assertEqual((pair["foreground"], pair["background"]), ("#777777", "#ffffff"))
        self.assertFalse(pair["passes"])
        self.assertEqual(pair["thresholds"], [
            {"level": "AA", "text": "normal", "threshold": 4.5, "passes": False},
            {"level": "AA", "text": "large", "threshold": 3.0, "passes": True},
            {"level": "AAA", "text": "normal", "threshold": 7.0, "passes": False},
            {"level": "AAA", "text": "large", "threshold": 4.5, "passes": False},
        ])

    def test_selected_exit_policy_is_unchanged_in_both_batch_modes(self):
        for extra in (("--also-background", "#000000"),
                      ("--also-pair", "#ffffff", "#000000")):
            with self.subTest(extra=extra):
                for level, expected in (("AA", 0), ("AAA", 1)):
                    args = ("#777777", "#ffffff", *extra, "--text", "large",
                            "--level", level, "--format", "json")
                    ordinary = self.run_cli(*args)
                    matrix = self.run_cli(*args, "--all-thresholds")
                    self.assertEqual(ordinary.returncode, expected)
                    self.assertEqual(matrix.returncode, expected)
                    report = json.loads(matrix.stdout)
                    self.assertEqual(report["passes"], expected == 0)
                    self.assertEqual(len(report["pairs"]), 2)
                    self.assertEqual(report["pairs"][1]["background"], "#000000")
                    self.assertTrue(report["pairs"][1]["passes"])

    def test_display_does_not_round_to_an_unselected_threshold(self):
        args = ("#cd25c5", "#ffffff", "--text", "large", "--all-thresholds")
        run = self.run_cli(*args)
        self.assertEqual(run.returncode, 0)
        self.assertNotIn("Contrast 4.5000:1", run.stdout)
        self.assertIn("AA normal (minimum 4.5:1): FAIL", run.stdout)
        self.assertIn("AAA large (minimum 4.5:1): FAIL", run.stdout)
        self.assertIn("AA large (minimum 3:1): PASS", run.stdout)

    def test_invalid_later_color_emits_no_partial_matrix(self):
        run = self.run_cli("#000000", "#ffffff", "--also-pair", "#fff", "#000000",
                           "--all-thresholds", "--format", "json")
        self.assertEqual(run.returncode, 2)
        self.assertEqual(run.stdout, "")

    def test_default_single_pair_json_is_unchanged(self):
        run = self.run_cli("#000000", "#ffffff", "--format", "json")
        self.assertEqual(run.returncode, 0)
        self.assertEqual(json.loads(run.stdout), {
            "ratio": 21.0, "threshold": 4.5, "text": "normal", "level": "AA", "passes": True,
        })


if __name__ == "__main__":
    unittest.main()
