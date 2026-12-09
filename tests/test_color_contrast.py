"""Numerical and CLI regression cases for the limited text-color checker."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from color_contrast import luminance, parse_color, ratio  # noqa: E402


class ContrastCalculationTests(unittest.TestCase):
    def test_extreme_opposites_are_21_to_one(self):
        self.assertAlmostEqual(ratio("#000000", "#FFFFFF"), 21.0)

    def test_identical_colors_are_one_to_one(self):
        self.assertEqual(ratio("#000000", "#000000"), 1.0)

    def test_direction_does_not_change_ratio(self):
        self.assertEqual(ratio("#777777", "#ffffff"), ratio("#ffffff", "#777777"))

    def test_luminance_reference_values(self):
        self.assertAlmostEqual(luminance((255, 0, 0)), 0.2126)
        self.assertAlmostEqual(luminance((0, 255, 0)), 0.7152)
        self.assertAlmostEqual(luminance((0, 0, 255)), 0.0722)

    def test_lower_and_upper_case_hex(self):
        self.assertEqual(parse_color("#aBcDeF"), (171, 205, 239))

    def test_invalid_or_transparent_colors_are_rejected(self):
        for value in ("red", "777777", "#fff", "#000000ff", "#fffffg", "#fff\nff", " #000000"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_color(value)

    def test_unrounded_near_threshold_fails(self):
        # #777 on white is roughly 4.478:1: too low for 4.5 despite appearances.
        value = ratio("#777777", "#ffffff")
        self.assertGreater(value, 4.4)
        self.assertLess(value, 4.5)


class ContrastCliTests(unittest.TestCase):
    @staticmethod
    def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-I", str(ROOT / "tools/color_contrast.py"), *args],
            capture_output=True, text=True, check=False,
        )

    def test_black_white_passes_default_aa(self):
        run = self.run_cli("#000000", "#ffffff")
        self.assertEqual(run.returncode, 0)
        self.assertIn("Contrast 21.0000:1", run.stdout)
        self.assertIn("PASS", run.stdout)

    def test_near_threshold_fails_without_rounding(self):
        run = self.run_cli("#777777", "#ffffff")
        self.assertEqual(run.returncode, 1)
        self.assertIn("FAIL", run.stdout)

    def test_display_distinguishes_ratios_that_round_to_the_threshold(self):
        for color, expected_exit in (("#cd25c5", 1), ("#3b8463", 0)):
            with self.subTest(color=color):
                run = self.run_cli(color, "#ffffff")
                machine = self.run_cli(color, "#ffffff", "--format", "json")
                self.assertEqual(run.returncode, expected_exit)
                self.assertEqual(machine.returncode, expected_exit)
                payload = json.loads(machine.stdout)
                self.assertEqual(f"{payload['ratio']:.4f}", "4.5000")
                self.assertNotEqual(payload["ratio"], 4.5)
                self.assertIn(f"Contrast {payload['ratio']}:1", run.stdout)
                self.assertIn("PASS" if expected_exit == 0 else "FAIL", run.stdout)

    def test_large_aa_can_pass_when_normal_aa_fails(self):
        run = self.run_cli("#777777", "#ffffff", "--text", "large")
        self.assertEqual(run.returncode, 0)

    def test_aaa_has_higher_threshold(self):
        run = self.run_cli("#777777", "#ffffff", "--level", "AAA")
        self.assertEqual(run.returncode, 1)

    def test_json_report_is_machine_readable(self):
        run = self.run_cli("#000000", "#ffffff", "--format", "json")
        self.assertEqual(run.returncode, 0)
        payload = json.loads(run.stdout)
        self.assertTrue(payload["passes"])
        self.assertEqual(payload["ratio"], 21.0)
        self.assertEqual(payload["threshold"], 4.5)

    def test_bad_hex_exits_two_without_traceback(self):
        run = self.run_cli("#123", "#ffffff")
        self.assertEqual(run.returncode, 2)
        self.assertIn("#RRGGBB", run.stderr)
        self.assertNotIn("Traceback", run.stderr)

    def test_two_backgrounds_both_must_meet_threshold(self):
        for foreground, first, second, expected in (
            ("#767676", "#ffffff", "#000000", [True, True]),
            ("#777777", "#ffffff", "#000000", [False, True]),
            ("#777777", "#000000", "#ffffff", [True, False]),
            ("#000000", "#000000", "#111111", [False, False]),
        ):
            with self.subTest(foreground=foreground, first=first, second=second):
                run = self.run_cli(foreground, first, "--also-background", second,
                                   "--format", "json")
                self.assertEqual(run.returncode, 0 if all(expected) else 1)
                payload = json.loads(run.stdout)
                self.assertEqual(payload["foreground"], foreground)
                self.assertEqual(payload["passes"], all(expected))
                self.assertEqual(payload["pairs"], [
                    {"background": bg, "ratio": ratio(foreground, bg), "passes": passes}
                    for bg, passes in zip((first, second), expected, strict=True)
                ])
                self.assertNotIn("ratio", payload)

    def test_two_background_text_labels_and_unrounded_threshold(self):
        run = self.run_cli("#cd25c5", "#ffffff", "--also-background", "#000000")
        self.assertEqual(run.returncode, 1)
        first, second = run.stdout.splitlines()
        self.assertIn(f"On #ffffff: Contrast {ratio('#cd25c5', '#ffffff')}:1", first)
        self.assertTrue(first.endswith("FAIL"))
        self.assertTrue(second.startswith("On #000000: Contrast "))
        self.assertTrue(second.endswith("PASS"))

    def test_invalid_second_background_has_no_partial_report(self):
        run = self.run_cli("#000000", "#ffffff", "--also-background", "#fff",
                           "--format", "json")
        self.assertEqual(run.returncode, 2)
        self.assertEqual(run.stdout, "")
        self.assertIn("#RRGGBB", run.stderr)

    def test_two_backgrounds_use_same_selected_threshold(self):
        run = self.run_cli("#777777", "#ffffff", "--also-background", "#000000",
                           "--text", "large", "--format", "json")
        self.assertEqual(run.returncode, 0)
        self.assertEqual(json.loads(run.stdout)["threshold"], 3.0)

    def test_repeated_backgrounds_include_every_pair_in_order(self):
        for middle, expected in (("#000000", 1), ("#dddddd", 0)):
            with self.subTest(middle=middle):
                run = self.run_cli("#000000", "#ffffff", "--also-background", middle,
                                   "--also-background", "#eeeeee", "--format", "json")
                self.assertEqual(run.returncode, expected)
                report = json.loads(run.stdout)
                self.assertEqual(report["passes"], expected == 0)
                self.assertEqual(report["pairs"], [
                    {"background": bg, "ratio": ratio("#000000", bg),
                     "passes": ratio("#000000", bg) >= 4.5}
                    for bg in ("#ffffff", middle, "#eeeeee")
                ])

    def test_invalid_earlier_background_is_not_overwritten(self):
        run = self.run_cli("#000000", "#ffffff", "--also-background", "#fff",
                           "--also-background", "#eeeeee", "--format", "json")
        self.assertEqual(run.returncode, 2)
        self.assertEqual(run.stdout, "")
        self.assertIn("#RRGGBB", run.stderr)

    def test_explicit_pairs_keep_both_colors_and_order(self):
        for middle, expected in (("#111111", 0), ("#eeeeee", 1)):
            with self.subTest(middle=middle):
                run = self.run_cli("#000000", "#ffffff", "--also-pair", "#eeeeee", middle,
                                   "--also-pair", "#111111", "#eeeeee", "--format", "json")
                self.assertEqual(run.returncode, expected)
                report = json.loads(run.stdout)
                self.assertEqual(report, {
                    "threshold": 4.5, "text": "normal", "level": "AA", "passes": expected == 0,
                    "pairs": [
                        {"foreground": fg, "background": bg, "ratio": ratio(fg, bg),
                         "passes": ratio(fg, bg) >= 4.5}
                        for fg, bg in (("#000000", "#ffffff"), ("#eeeeee", middle),
                                       ("#111111", "#eeeeee"))
                    ],
                })

    def test_explicit_pair_text_labels_and_selected_threshold(self):
        run = self.run_cli("#777777", "#ffffff", "--also-pair", "#ffffff", "#000000",
                           "--text", "large")
        self.assertEqual(run.returncode, 0)
        first, second = run.stdout.splitlines()
        self.assertTrue(first.startswith("#777777 on #ffffff: Contrast "))
        self.assertTrue(second.startswith("#ffffff on #000000: Contrast "))
        self.assertTrue(all(line.endswith("(minimum 3:1): PASS") for line in (first, second)))

    def test_invalid_explicit_pair_has_no_partial_report(self):
        for foreground, background in (("#fff", "#000000"), ("#ffffff", "#000")):
            with self.subTest(foreground=foreground, background=background):
                run = self.run_cli("#000000", "#ffffff", "--also-pair", foreground, background,
                                   "--format", "json")
                self.assertEqual(run.returncode, 2)
                self.assertEqual(run.stdout, "")
                self.assertIn("#RRGGBB", run.stderr)

    def test_mixed_additional_modes_are_rejected(self):
        run = self.run_cli("#000000", "#ffffff", "--also-background", "#eeeeee",
                           "--also-pair", "#ffffff", "#000000", "--format", "json")
        self.assertEqual(run.returncode, 2)
        self.assertEqual(run.stdout, "")
        self.assertIn("not allowed with", run.stderr)

    def test_single_pair_json_contract_is_unchanged(self):
        run = self.run_cli("#000000", "#ffffff", "--format", "json")
        self.assertEqual(json.loads(run.stdout), {
            "ratio": 21.0, "threshold": 4.5, "text": "normal",
            "level": "AA", "passes": True,
        })


    def test_markdown_single_pair_for_review(self):
        run = self.run_cli("#000000", "#ffffff", "--format", "markdown")
        self.assertEqual(run.returncode, 0)
        self.assertIn("Overall: PASS.", run.stdout)
        self.assertIn("| `#000000` | `#ffffff` | 21.0000:1 | PASS |", run.stdout)
        self.assertIn("not rendered accessibility conformance", run.stdout)

    def test_markdown_batch_keeps_order_and_precise_threshold(self):
        run = self.run_cli("#cd25c5", "#ffffff", "--also-pair", "#ffffff", "#000000",
                           "--format", "markdown")
        self.assertEqual(run.returncode, 1)
        self.assertIn("Overall: FAIL.", run.stdout)
        rows = [line for line in run.stdout.splitlines() if line.startswith("| `")]
        self.assertEqual(rows, [
            f"| `#cd25c5` | `#ffffff` | {ratio('#cd25c5', '#ffffff')}:1 | FAIL |",
            "| `#ffffff` | `#000000` | 21.0000:1 | PASS |",
        ])

    def test_markdown_all_thresholds_keep_selected_exit_policy(self):
        run = self.run_cli("#777777", "#ffffff", "--text", "large",
                           "--all-thresholds", "--format", "markdown")
        self.assertEqual(run.returncode, 0)
        self.assertIn("AA normal | AA large | AAA normal | AAA large |", run.stdout)
        self.assertIn("| PASS | FAIL | PASS | FAIL | FAIL |", run.stdout)

    def test_markdown_shared_foreground_and_invalid_batch(self):
        run = self.run_cli("#000000", "#ffffff", "--also-background", "#eeeeee",
                           "--format", "markdown")
        self.assertEqual(run.returncode, 0)
        self.assertIn("| `#000000` | `#eeeeee` |", run.stdout)
        invalid = self.run_cli("#000000", "#ffffff", "--also-background", "#fff",
                               "--format", "markdown")
        self.assertEqual(invalid.returncode, 2)
        self.assertEqual(invalid.stdout, "")

    def test_non_text_uses_distinct_numeric_policy(self):
        for foreground, expected in (("#777777", 0), ("#aaaaaa", 1)):
            with self.subTest(foreground=foreground):
                run = self.run_cli(foreground, "#ffffff", "--non-text", "--format", "json")
                self.assertEqual(run.returncode, expected)
                self.assertEqual(json.loads(run.stdout), {
                    "criterion": "1.4.11", "level": "AA", "threshold": 3.0,
                    "ratio": ratio(foreground, "#ffffff"), "passes": expected == 0,
                })
        self.assertEqual(self.run_cli("#777777", "#ffffff").returncode, 1)

    def test_non_text_batch_reports_and_exit_status(self):
        for output in ("text", "markdown", "json"):
            with self.subTest(output=output):
                run = self.run_cli("#777777", "#ffffff", "--also-pair", "#aaaaaa", "#ffffff",
                                   "--non-text", "--format", output)
                self.assertEqual(run.returncode, 1)
                if output == "json":
                    report = json.loads(run.stdout)
                    self.assertEqual(report["criterion"], "1.4.11")
                    self.assertEqual([pair["passes"] for pair in report["pairs"]], [True, False])
                else:
                    self.assertIn("AA non-text (SC 1.4.11)", run.stdout)
                    self.assertIn("PASS", run.stdout)
                    self.assertIn("FAIL", run.stdout)
                    self.assertNotIn("normal text", run.stdout)

    def test_non_text_boundary_is_not_rounded_into_a_pass(self):
        # Both ratios display as 3.0000 at four decimal places, but only
        # the second meets the numeric threshold. Preserve that distinction.
        for color, expected_exit in (("#189fd9", 1), ("#e36f99", 0)):
            with self.subTest(color=color):
                machine = self.run_cli(color, "#ffffff", "--non-text", "--format", "json")
                self.assertEqual(machine.returncode, expected_exit)
                payload = json.loads(machine.stdout)
                self.assertEqual(payload["threshold"], 3.0)
                self.assertEqual(f"{payload['ratio']:.4f}", "3.0000")
                self.assertNotEqual(payload["ratio"], 3.0)
                self.assertEqual(payload["passes"], expected_exit == 0)
                self.assertEqual(payload["ratio"] >= 3.0, expected_exit == 0)
                status = "PASS" if expected_exit == 0 else "FAIL"
                for output in ("text", "markdown"):
                    with self.subTest(output=output):
                        run = self.run_cli(color, "#ffffff", "--non-text", "--format", output)
                        self.assertEqual(run.returncode, expected_exit)
                        self.assertIn(f"{payload['ratio']}:1", run.stdout)
                        self.assertNotIn("3.0000:1", run.stdout)
                        self.assertIn(status, run.stdout)

    def test_non_text_shared_foreground_preserves_adjacent_colors(self):
        for second, expected_exit in (("#000000", 0), ("#777777", 1)):
            with self.subTest(second=second):
                run = self.run_cli("#777777", "#ffffff", "--also-background", second,
                                   "--non-text", "--format", "json")
                self.assertEqual(run.returncode, expected_exit)
                self.assertEqual(json.loads(run.stdout), {
                    "criterion": "1.4.11", "level": "AA", "threshold": 3.0,
                    "passes": expected_exit == 0, "foreground": "#777777",
                    "pairs": [
                        {"background": "#ffffff", "ratio": ratio("#777777", "#ffffff"),
                         "passes": True},
                        {"background": second, "ratio": ratio("#777777", second),
                         "passes": expected_exit == 0},
                    ],
                })

    def test_non_text_rejects_text_only_options(self):
        for options in (("--text", "normal"), ("--level", "AA"), ("--all-thresholds",)):
            with self.subTest(options=options):
                run = self.run_cli("#000000", "#ffffff", "--non-text", *options)
                self.assertEqual(run.returncode, 2)
                self.assertEqual(run.stdout, "")
                self.assertIn("--non-text cannot be combined", run.stderr)

    def test_non_text_invalid_batch_has_no_partial_report(self):
        run = self.run_cli("#000000", "#ffffff", "--non-text", "--also-background", "#fff",
                           "--format", "markdown")
        self.assertEqual(run.returncode, 2)
        self.assertEqual(run.stdout, "")


if __name__ == "__main__":
    unittest.main()
