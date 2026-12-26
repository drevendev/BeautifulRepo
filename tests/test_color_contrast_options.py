"""CLI contracts for optional black and white foreground alternatives."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "tools" / "color_contrast.py"


class ForegroundOptionsTests(unittest.TestCase):
    @staticmethod
    def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, "-I", str(TOOL), *args],
                              capture_output=True, text=True, check=False)

    def test_candidate_pass_does_not_replace_selected_failure(self):
        result = self.run_cli("#777777", "#ffffff", "--foreground-options", "--format", "json")
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertFalse(report["passes"])
        pair, = report["pairs"]
        self.assertEqual(pair["foreground"], "#777777")
        self.assertFalse(pair["passes"])
        self.assertEqual(pair["foreground_options"], [
            {"foreground": "#000000", "ratio": 21.0, "passes": True},
            {"foreground": "#ffffff", "ratio": 1.0, "passes": False},
        ])

    def test_both_candidates_can_fail_aaa(self):
        result = self.run_cli("#ffffff", "#777777", "--level", "AAA",
                              "--foreground-options", "--format", "json")
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertEqual(report["threshold"], 7.0)
        self.assertEqual([o["passes"] for o in report["pairs"][0]["foreground_options"]],
                         [False, False])

    def test_batch_options_are_per_background_not_one_shared_color(self):
        for mode in (("--also-background", "#000000"),
                     ("--also-pair", "#ffffff", "#000000")):
            with self.subTest(mode=mode):
                result = self.run_cli("#000000", "#ffffff", *mode,
                                      "--foreground-options", "--format", "json")
                self.assertEqual(result.returncode, 1 if mode[0] == "--also-background" else 0)
                pairs = json.loads(result.stdout)["pairs"]
                self.assertEqual([p["background"] for p in pairs], ["#ffffff", "#000000"])
                self.assertEqual([[o["passes"] for o in p["foreground_options"]] for p in pairs],
                                 [[True, False], [False, True]])

    def test_text_and_markdown_keep_selected_status_and_candidates(self):
        for output in ("text", "markdown"):
            with self.subTest(output=output):
                result = self.run_cli("#777777", "#ffffff", "--foreground-options",
                                      "--all-thresholds", "--format", output)
                self.assertEqual(result.returncode, 1)
                if output == "text":
                    self.assertIn("Candidate #000000: 21.0000:1 PASS", result.stdout)
                    self.assertIn("Candidate #ffffff: 1.0000:1 FAIL", result.stdout)
                else:
                    self.assertIn("Overall: FAIL.", result.stdout)
                    self.assertIn("Black foreground | White foreground |", result.stdout)
                    self.assertIn("| 21.0000:1 PASS | 1.0000:1 FAIL |", result.stdout)
                    rows = [line for line in result.stdout.splitlines() if line.startswith("|")]
                    self.assertEqual(len({line.count("|") for line in rows}), 1)

    def test_non_text_and_invalid_batch(self):
        valid = self.run_cli("#777777", "#ffffff", "--non-text", "--foreground-options",
                             "--format", "json")
        self.assertEqual(valid.returncode, 0)
        report = json.loads(valid.stdout)
        self.assertEqual(report["criterion"], "1.4.11")
        self.assertEqual(report["threshold"], 3.0)
        self.assertNotIn("text", report)
        for output in ("text", "markdown", "json"):
            with self.subTest(output=output):
                invalid = self.run_cli("#000000", "#ffffff", "--also-background", "#fff",
                                       "--foreground-options", "--format", output)
                self.assertEqual(invalid.returncode, 2)
                self.assertEqual(invalid.stdout, "")

    def test_default_single_pair_contract_unchanged(self):
        result = self.run_cli("#000000", "#ffffff", "--format", "json")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout), {
            "ratio": 21.0, "threshold": 4.5, "text": "normal", "level": "AA", "passes": True,
        })


if __name__ == "__main__":
    unittest.main()
