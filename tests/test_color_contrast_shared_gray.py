"""Regression coverage for the opt-in shared neutral gray contrast inventory."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from color_contrast import ratio, shared_gray_options  # noqa: E402


class SharedGrayTests(unittest.TestCase):
    def test_exact_inventory_matches_individual_color_checks(self):
        for backgrounds in (["#000000", "#ffffff"], ["#777777"],
                            ["#103f80", "#dfb734"], ["#000000", "#808080", "#ffffff"]):
            for threshold in (3.0, 4.5, 7.0):
                with self.subTest(backgrounds=backgrounds, threshold=threshold):
                    result = shared_gray_options(backgrounds, threshold)
                    actual = []
                    for item in result["ranges"]:
                        first, last = (int(item[key][1:3], 16) for key in ("first", "last"))
                        actual.extend(range(first, last + 1))
                    expected = [
                        shade for shade in range(256)
                        if all(ratio("#" + f"{shade:02x}" * 3, bg) >= threshold
                               for bg in backgrounds)
                    ]
                    self.assertEqual(expected, actual)
                    self.assertEqual(len(expected), result["count"])

    @staticmethod
    def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-I", str(ROOT / "tools/color_contrast.py"), *args],
            capture_output=True, text=True, check=False,
        )

    def test_shared_options_are_advisory_in_all_formats(self):
        base = ("#777777", "#ffffff", "--also-background", "#000000")
        for fmt in ("text", "markdown", "json"):
            with self.subTest(fmt=fmt):
                result = self.run_cli(*base, "--shared-gray-options", "--format", fmt)
                self.assertEqual(1, result.returncode, result.stderr)
                if fmt == "json":
                    report = json.loads(result.stdout)
                    self.assertFalse(report["passes"])
                    self.assertEqual(report["shared_gray_options"], {
                        "count": 2, "ranges": [{"first": "#757575", "last": "#767676"}],
                    })
                    self.assertEqual([False, True], [pair["passes"] for pair in report["pairs"]])
                else:
                    self.assertIn("2 of 256; #757575 to #767676", result.stdout)

    def test_selected_threshold_and_empty_inventory(self):
        result = self.run_cli("#ffffff", "#000000", "--also-pair", "#000000", "#ffffff",
                              "--level", "AAA", "--all-thresholds",
                              "--shared-gray-options", "--format", "json")
        self.assertEqual(0, result.returncode, result.stderr)
        report = json.loads(result.stdout)
        self.assertTrue(report["passes"])
        self.assertEqual(report["shared_gray_options"], {"count": 0, "ranges": []})

    def test_non_text_and_per_pair_alternatives_compose(self):
        result = self.run_cli("#ffffff", "#000000", "--non-text", "--foreground-options",
                              "--shared-gray-options", "--format", "json")
        self.assertEqual(0, result.returncode, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["criterion"], "1.4.11")
        self.assertEqual(report["shared_gray_options"], shared_gray_options(["#000000"], 3.0))
        self.assertEqual(len(report["pairs"][0]["foreground_options"]), 2)

    def test_invalid_input_emits_no_partial_inventory(self):
        result = self.run_cli("#000000", "#ffffff", "--also-background", "#fff",
                              "--shared-gray-options", "--format", "json")
        self.assertEqual(2, result.returncode)
        self.assertEqual("", result.stdout)


if __name__ == "__main__":
    unittest.main()
