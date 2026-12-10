"""Offline contract for preserving diagnostics after a live browser failure."""
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


def step_env_line(step, key):
    return next(
        line.strip() for line in step.splitlines()
        if line.strip().startswith(key + ":")
    )


class TradeEvidenceWorkflowTests(unittest.TestCase):
    def test_asset_comparison_survives_browser_failure_without_masking_it(self):
        for filename, observation in (
            ("trade-pages-visual.yml", "Observe served data"),
            ("trade-pages-zoom.yml", "Exercise genuine Chromium"),
        ):
            with self.subTest(workflow=filename):
                text = (ROOT / ".github" / "workflows" / filename).read_text(
                    encoding="utf-8"
                )
                steps = text.split("      - name: ")
                setup = next(s for s in steps if s.startswith("Install "))
                browser = next(s for s in steps if s.startswith(observation))
                compare = next(
                    s for s in steps
                    if s.startswith("Compare served HTML CSS JS")
                )
                artifact = next(s for s in steps if "uses: actions/upload-artifact@" in s)
                self.assertIn("id: browser-tooling", setup)
                self.assertIn(
                    "if: ${{ !cancelled() && matrix.target == 'live' && steps.browser-tooling.outcome == 'success' }}",
                    compare,
                )
                self.assertIn("run: node case-studies/trade-served-assets.mjs", compare)
                self.assertLess(steps.index(setup), steps.index(browser))
                self.assertLess(steps.index(browser), steps.index(compare))
                self.assertLess(steps.index(compare), steps.index(artifact))
                self.assertNotIn("continue-on-error:", text)
                self.assertIn("if: always()", artifact)
                for key in ("TARGET_ROOT", "OUTPUT_DIR", "TARGET_URL"):
                    self.assertEqual(step_env_line(browser, key), step_env_line(compare, key))

    def test_both_workflows_recheck_asset_comparison_changes(self):
        for filename in ("trade-pages-visual.yml", "trade-pages-zoom.yml"):
            with self.subTest(workflow=filename):
                text = (ROOT / ".github" / "workflows" / filename).read_text(
                    encoding="utf-8"
                )
                for path in ("trade-served-assets.mjs", "trade-served-assets.test.mjs"):
                    self.assertIn(f"- 'case-studies/{path}'", text)
                self.assertIn(
                    "node --test case-studies/trade-served-assets.test.mjs", text
                )

    def test_pinned_and_live_browser_observations_are_separate(self):
        for filename, observation in (
            ("trade-pages-visual.yml", "Observe served data"),
            ("trade-pages-zoom.yml", "Exercise genuine Chromium"),
        ):
            with self.subTest(workflow=filename):
                text = (ROOT / ".github" / "workflows" / filename).read_text(
                    encoding="utf-8"
                )
                steps = text.split("      - name: ")
                browser = next(s for s in steps if s.startswith(observation))
                artifact = next(s for s in steps if "uses: actions/upload-artifact@" in s)
                self.assertIn("fail-fast: false", text)
                self.assertIn("target: [pinned, live]", text)
                self.assertIn("TARGET_MODE: ${{ matrix.target }}", browser)
                self.assertIn("http://127.0.0.1:8765/", browser)
                self.assertIn('if [[ "$TARGET_MODE" == pinned ]]; then', browser)
                self.assertIn('python3 -m http.server 8765 --bind 127.0.0.1', browser)
                self.assertIn('--directory "$TARGET_ROOT/docs"', browser)
                self.assertIn('kill -0 "$fixture_pid"', browser)
                self.assertIn("-${{ matrix.target }}", artifact)
                for path in ("trade-browser-target.mjs", "trade-browser-target.test.mjs"):
                    self.assertIn(f"- 'case-studies/{path}'", text)
                self.assertIn("node --test case-studies/trade-browser-target.test.mjs", text)
