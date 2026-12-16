"""Execute the copyable saved-receipt comparison from the MCP guide.

Uses actual offline preview results and synthetic host receipts. No SDK,
model host, network access or real host acceptance is involved.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[1]
GUIDE = REPO / "guides" / "local-mcp.md"
SERVER = REPO / "integrations" / "mcp_server.py"
TOOLS = ("audit_repository", "check_documentation_links", "check_html_navigation")
PRIVATE_MARKER = "synthetic-private-destination.md"


class SavedReceiptRecipeTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.directory = Path(scratch.name).resolve()
        source = GUIDE.read_text(encoding="utf-8")
        section = source.split("#### Compare saved receipts without printing findings", 1)[1]
        recipe = section.split("```python\n", 1)[1].split("\n```", 1)[0]
        self.script = self.directory / "compare_receipts.py"
        self.script.write_text(recipe, encoding="utf-8")
        self.target = self.directory / "target"

    def preview(self, *mode, profile="public"):
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(SERVER), "--root", str(self.target),
             "--profile", profile, *mode],
            cwd=REPO, capture_output=True, encoding="utf-8", timeout=60,
        )
        self.assertEqual(result.stderr, "")
        return result.returncode, json.loads(result.stdout)

    def compare(self, baseline, host, code, profile="public", mode="plain"):
        baseline_path = self.directory / "baseline.json"
        host_path = self.directory / "host.json"
        baseline_path.write_text(json.dumps(baseline, indent=2), encoding="utf-8")
        host_path.write_text(json.dumps(host, sort_keys=True), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(self.script), str(baseline_path),
             str(host_path), str(code), profile, mode],
            cwd=self.directory, capture_output=True, encoding="utf-8", timeout=20,
        )
        self.assertNotIn(PRIVATE_MARKER, result.stdout + result.stderr)
        return result

    def test_recipe_matches_individual_previews_for_all_suite_exit_codes(self):
        for expected_exit, readme in (
            (2, None),
            (0, b"# Synthetic repository\n"),
            (1, f"# Synthetic repository\n\n[Missing]({PRIVATE_MARKER})\n".encode()),
        ):
            with self.subTest(expected_exit=expected_exit):
                if readme is not None:
                    self.target.mkdir(exist_ok=True)
                    (self.target / "README.md").write_bytes(readme)
                code, baseline = self.preview("--check-all")
                self.assertEqual(code, expected_exit)
                # Separate offline invocations stand in for saved host objects.
                host = {}
                for name in TOOLS:
                    tool_exit, host[name] = self.preview("--check-only", name)
                    self.assertEqual(tool_exit, host[name]["exit_code"])
                if expected_exit == 1:
                    self.assertIn(PRIVATE_MARKER, json.dumps(baseline))
                comparison = self.compare(baseline, host, code)
                self.assertEqual(comparison.returncode, 0)
                self.assertEqual(comparison.stderr, "")
                self.assertEqual(
                    comparison.stdout.strip(),
                    "PARITY: all three tool objects match (not a host acceptance verdict)",
                )
                if readme is None:
                    self.assertFalse(self.target.exists())
                else:
                    self.assertEqual(list(self.target.iterdir()), [self.target / "README.md"])
                    self.assertEqual((self.target / "README.md").read_bytes(), readme)

    def test_mismatch_and_invalid_input_do_not_disclose_evidence(self):
        self.target.mkdir()
        (self.target / "README.md").write_text(
            f"# Example\n\n[Missing]({PRIVATE_MARKER})\n", encoding="utf-8",
        )
        code, baseline = self.preview("--check-all")
        self.assertEqual(code, 1)
        self.assertIn(PRIVATE_MARKER, json.dumps(baseline))
        host = copy.deepcopy(baseline["results"])
        changed = copy.deepcopy(host)
        changed["check_documentation_links"]["evidence"] = {"changed": PRIVATE_MARKER}
        result = self.compare(baseline, changed, code)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout.strip(), "MISMATCH: check_documentation_links")
        self.assertEqual(result.stderr, "")

        missing = copy.deepcopy(host)
        del missing["audit_repository"]
        contradictory = copy.deepcopy(baseline)
        contradictory["results"]["check_documentation_links"]["state"] = "incomplete"
        for label, saved, received, observed_exit in (
            ("missing tool", baseline, missing, code),
            ("wrong exit", baseline, host, 0),
            ("contradictory state", contradictory, host, code),
            ("prose instead of receipt", baseline, PRIVATE_MARKER, code),
        ):
            with self.subTest(label=label):
                result = self.compare(saved, received, observed_exit)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertEqual(
                    result.stderr.strip(), "Invalid comparison input (no parity decision)",
                )

    def test_equal_receipts_must_match_recorded_configuration(self):
        for available in (False, True):
            with self.subTest(available=available):
                if available:
                    self.target.mkdir()
                    (self.target / "README.md").write_text("# Example\n", encoding="utf-8")
                code, baseline = self.preview(
                    "--check-all", "--document-candidates", profile="private",
                )
                self.assertEqual(code, 0 if available else 2)
                host = copy.deepcopy(baseline["results"])
                result = self.compare(baseline, host, code, "private", "candidates")
                self.assertEqual(result.returncode, 0)
                for profile, mode in (("public", "candidates"), ("private", "plain")):
                    result = self.compare(baseline, host, code, profile, mode)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, "")
                contradictory = copy.deepcopy(baseline)
                contradictory["requested_profile"] = "public"
                result = self.compare(
                    contradictory, host, code, "public", "candidates",
                )
                self.assertEqual(result.returncode, 2)
