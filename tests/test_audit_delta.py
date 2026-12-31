"""Regression checks for the offline audit-delta reader and its honest coverage boundary."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "audit_delta.py"
AUDIT = ROOT / "tools" / "repo_audit.py"

spec = importlib.util.spec_from_file_location("audit_delta", TOOL)
delta = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(delta)


def report(*items, profile="public", read_files=None):
    counts = {severity: sum(item["severity"] == severity for item in items)
              for severity in delta.SEVERITIES}
    obj = {"schema_version": 1, "documents": {"readme": "README.md", "license": None,
            "contributing": None}, "read_files": ["README.md"] if read_files is None else read_files,
           "summary": counts, "findings": list(items)}
    if profile != "public":
        obj["profile"] = profile
    return obj


def finding(rule, severity="warning", line=1):
    return {"rule_id": rule, "severity": severity, "path": "README.md", "line": line}


class AuditDeltaTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.before = self.home / "before.json"
        self.after = self.home / "after.json"

    def run_cli(self, before, after, *options):
        self.before.write_text(json.dumps(before), encoding="utf-8")
        self.after.write_text(json.dumps(after), encoding="utf-8")
        return self.invoke(*options)

    def invoke(self, *options):
        return subprocess.run([sys.executable, "-I", str(TOOL), str(self.before),
                               str(self.after), *options], cwd=self.home,
                              capture_output=True, text=True, timeout=20, check=False)

    def test_show_signals_explains_each_selected_policy_without_changing_exit(self):
        old = report(finding("readme.placeholder"), finding("readme.placeholder"))
        new = report(finding("readme.placeholder"), read_files=[])
        options = ("--fail-on-increase", "warning", "--fail-on-after", "warning",
                   "--fail-on-coverage-change", "--fail-on-unread-documents")
        expected = [
            {"option": "--fail-on-increase", "value": "warning", "triggered": False},
            {"option": "--fail-on-after", "value": "warning", "triggered": True},
            {"option": "--fail-on-coverage-change", "value": None, "triggered": True},
            {"option": "--fail-on-unread-documents", "value": None, "triggered": True},
        ]
        for output_format in ("text", "json", "markdown"):
            with self.subTest(output_format=output_format):
                baseline = self.run_cli(old, new, *options, "--format", output_format)
                shown = self.run_cli(old, new, *options, "--format", output_format,
                                     "--show-signals", "--show-remaining")
                self.assertEqual(1, baseline.returncode, baseline.stderr)
                self.assertEqual(baseline.returncode, shown.returncode, shown.stderr)
                self.assertNotIn("README.md", shown.stdout)
                if output_format == "json":
                    payload = json.loads(shown.stdout)
                    self.assertEqual(expected, payload["signals"])
                    self.assertTrue(payload["remaining"])
                    self.assertNotIn("signals", json.loads(baseline.stdout))
                else:
                    for line in delta.signal_lines(expected):
                        self.assertIn(line, shown.stdout)
                    self.assertNotIn("--fail-on-increase:", baseline.stdout)
                none = self.run_cli(old, new, "--format", output_format, "--show-signals")
                self.assertEqual(0, none.returncode, none.stderr)
                if output_format == "json":
                    self.assertEqual([], json.loads(none.stdout)["signals"])
                else:
                    self.assertIn("No opt-in exit signals selected.", none.stdout)

    def test_show_signals_preserves_success_and_invalid_evidence(self):
        same = self.run_cli(report(), report(), "--show-signals", "--format", "json",
                            "--fail-on-after", "error", "--fail-on-increase", "never")
        self.assertEqual(0, same.returncode, same.stderr)
        self.assertEqual([{"option": "--fail-on-after", "value": "error",
                           "triggered": False}], json.loads(same.stdout)["signals"])
        invalid = self.run_cli(report(), report(profile="private"), "--show-signals")
        self.assertEqual(2, invalid.returncode, invalid.stderr)
        self.assertEqual("", invalid.stdout)

    def test_rule_policy_targets_after_report_independent_of_severity(self):
        old = report(finding("readme.placeholder"), finding("heading.skipped_level"))
        new = report(finding("readme.placeholder", "info"),
                     finding("readme.placeholder.extra"), finding("readme.title", "error"))
        options = ("--fail-on-rule", "readme.placeholder",
                   "--fail-on-rule", "heading.skipped_level",
                   "--fail-on-rule", "readme.placeholder")
        expected = [
            {"option": "--fail-on-rule", "value": "heading.skipped_level", "triggered": False},
            {"option": "--fail-on-rule", "value": "readme.placeholder", "triggered": True},
        ]
        for output_format in ("text", "json", "markdown"):
            with self.subTest(output_format=output_format):
                baseline = self.run_cli(old, new, "--format", output_format)
                guarded = self.run_cli(old, new, "--format", output_format, *options)
                shown = self.run_cli(old, new, "--format", output_format,
                                     *options, "--show-signals")
                self.assertEqual(0, baseline.returncode, baseline.stderr)
                self.assertEqual(1, guarded.returncode, guarded.stderr)
                self.assertEqual(baseline.stdout, guarded.stdout)
                self.assertEqual(1, shown.returncode, shown.stderr)
                if output_format == "json":
                    self.assertEqual(expected, json.loads(shown.stdout)["signals"])
                else:
                    for line in delta.signal_lines(expected):
                        self.assertIn(line, shown.stdout)
                self.assertNotIn("README.md", shown.stdout)

    def test_rule_policy_exact_match_removal_and_other_signals(self):
        old = report(finding("readme.placeholder"))
        new = report(finding("readme.placeholder.extra"))
        for rule in ("readme.placeholder", "readme", "missing.rule"):
            with self.subTest(rule=rule):
                result = self.run_cli(old, new, "--fail-on-rule", rule,
                                      "--show-signals", "--format", "json")
                self.assertEqual(0, result.returncode, result.stderr)
                self.assertFalse(json.loads(result.stdout)["signals"][0]["triggered"])
        combined = self.run_cli(old, new, "--fail-on-rule", "readme.placeholder",
                                "--fail-on-after", "warning", "--show-signals",
                                "--format", "json")
        self.assertEqual(1, combined.returncode, combined.stderr)
        self.assertEqual([True, False],
                         [row["triggered"] for row in json.loads(combined.stdout)["signals"]])

    def test_rule_policy_rejects_bad_syntax_and_preserves_input_validation(self):
        for rule in ("", "Readme.title", "readme.*", "x" * 81):
            with self.subTest(rule=rule):
                result = self.run_cli(report(), report(), "--fail-on-rule", rule)
                self.assertEqual(2, result.returncode, result.stderr)
                self.assertEqual("", result.stdout)
        invalid = self.run_cli(report(), report(profile="private"),
                               "--fail-on-rule", "readme.title", "--show-signals")
        self.assertEqual(2, invalid.returncode, invalid.stderr)
        self.assertEqual("", invalid.stdout)

    def test_rule_increase_policy_preserves_existing_debt_and_targets_exact_ids(self):
        old = report(finding("readme.placeholder"), finding("heading.skipped_level"),
                     finding("readme.title", "error"))
        new = report(finding("readme.placeholder"), finding("readme.placeholder", line=2),
                     finding("heading.skipped_level"), finding("readme.title", "error"),
                     finding("readme.title.extra", "error"))
        options = ("--fail-on-rule-increase", "readme.placeholder",
                   "--fail-on-rule-increase", "heading.skipped_level",
                   "--fail-on-rule-increase", "readme.title",
                   "--fail-on-rule-increase", "readme.placeholder")
        expected = [
            {"option": "--fail-on-rule-increase", "value": "heading.skipped_level",
             "triggered": False},
            {"option": "--fail-on-rule-increase", "value": "readme.placeholder",
             "triggered": True},
            {"option": "--fail-on-rule-increase", "value": "readme.title",
             "triggered": False},
        ]
        for output_format in ("text", "json", "markdown"):
            with self.subTest(output_format=output_format):
                baseline = self.run_cli(old, new, "--format", output_format)
                guarded = self.run_cli(old, new, "--format", output_format, *options)
                shown = self.run_cli(old, new, "--format", output_format,
                                     *options, "--show-signals")
                self.assertEqual(0, baseline.returncode, baseline.stderr)
                self.assertEqual(1, guarded.returncode, guarded.stderr)
                self.assertEqual(baseline.stdout, guarded.stdout)
                self.assertEqual(1, shown.returncode, shown.stderr)
                if output_format == "json":
                    self.assertEqual(expected, json.loads(shown.stdout)["signals"])
                else:
                    for line in delta.signal_lines(expected):
                        self.assertIn(line, shown.stdout)
        unchanged = self.run_cli(old, old, "--fail-on-rule-increase", "readme.placeholder")
        self.assertEqual(0, unchanged.returncode, unchanged.stderr)

    def test_rule_increase_policy_severity_buckets_and_validation(self):
        old = report(finding("readme.placeholder"), finding("readme.placeholder"))
        option = "--fail-on-rule-increase"
        for new, expected in (
            (report(), 0),
            (report(finding("readme.placeholder")), 0),
            (report(finding("readme.placeholder", "info")), 1),
            (report(finding("readme.placeholder", "error")), 1),
            (report(finding("readme.placeholder.extra")), 0),
        ):
            with self.subTest(new=new):
                result = self.run_cli(old, new, option, "readme.placeholder",
                                      "--show-signals", "--format", "json")
                self.assertEqual(expected, result.returncode, result.stderr)
                self.assertEqual(bool(expected), json.loads(result.stdout)["signals"][0]["triggered"])
        combined = self.run_cli(old, old, option, "readme.placeholder",
                                "--fail-on-rule", "readme.placeholder",
                                "--show-signals", "--format", "json")
        self.assertEqual(1, combined.returncode, combined.stderr)
        self.assertEqual([True, False],
                         [row["triggered"] for row in json.loads(combined.stdout)["signals"]])
        for before, after, rule in (
            (old, old, "readme.*"),
            (old, report(profile="private"), "readme.placeholder"),
        ):
            with self.subTest(rule=rule):
                result = self.run_cli(before, after, option, rule)
                self.assertEqual(2, result.returncode, result.stderr)
                self.assertEqual("", result.stdout)

    def test_show_remaining_includes_unchanged_rules_and_excludes_removed(self):
        old = report(finding("readme.placeholder"), finding("readme.placeholder"),
                     finding("readme.title", "error"), finding("link.vague_text", "info"))
        new = report(finding("readme.placeholder"), finding("readme.placeholder"),
                     finding("link.vague_text", "info"), finding("heading.skipped_level"))
        expected = [
            {"severity": "warning", "rule_id": "heading.skipped_level", "count": 1},
            {"severity": "warning", "rule_id": "readme.placeholder", "count": 2},
            {"severity": "info", "rule_id": "link.vague_text", "count": 1},
        ]
        for output_format in ("text", "json", "markdown"):
            with self.subTest(output_format=output_format):
                baseline = self.run_cli(old, new, "--format", output_format,
                                        "--fail-on-after", "warning")
                result = self.run_cli(old, new, "--format", output_format,
                                      "--fail-on-after", "warning", "--show-remaining")
                self.assertEqual(1, baseline.returncode, baseline.stderr)
                self.assertEqual(baseline.returncode, result.returncode, result.stderr)
                self.assertNotIn("README.md", result.stdout)
                if output_format == "json":
                    payload = json.loads(result.stdout)
                    self.assertEqual(expected, payload.pop("remaining"))
                    self.assertEqual(json.loads(baseline.stdout), payload)
                else:
                    self.assertNotIn("Remaining rule counts (after)", baseline.stdout)
                    remaining = result.stdout.split("Remaining rule counts (after)", 1)[1]
                    self.assertIn("readme.placeholder", remaining)
                    self.assertIn("link.vague_text", remaining)
                    self.assertNotIn("readme.title", remaining)
                    if output_format == "markdown":
                        self.assertIn("| readme.placeholder | warning | 2 |", remaining)
                    else:
                        self.assertIn("WARNING [readme.placeholder]: 2", remaining)

    def test_show_remaining_empty_is_not_a_certification(self):
        for output_format in ("text", "json", "markdown"):
            with self.subTest(output_format=output_format):
                result = self.run_cli(report(), report(), "--format", output_format,
                                      "--show-remaining")
                self.assertEqual(0, result.returncode, result.stderr)
                if output_format == "json":
                    self.assertEqual([], json.loads(result.stdout)["remaining"])
                else:
                    self.assertIn("None reported.", result.stdout)
                    self.assertIn("not proof" if output_format == "text" else
                                  "does not prove", result.stdout)

    def test_rule_counts_not_line_numbers_drive_comparison(self):
        old = report(finding("readme.placeholder", line=2),
                     finding("readme.placeholder", line=3), finding("link.vague_text", "info"))
        new = report(finding("readme.placeholder", line=10))
        result = self.run_cli(old, new, "--format", "json")
        self.assertEqual(0, result.returncode, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["before"], {"error": 0, "warning": 2, "info": 1})
        self.assertEqual(payload["after"], {"error": 0, "warning": 1, "info": 0})
        self.assertEqual([(r["rule_id"], r["delta"]) for r in payload["changes"]],
                         [("readme.placeholder", -1), ("link.vague_text", -1)])
        self.assertFalse(payload["coverage_changed"])
        self.assertNotIn("README.md", result.stdout)

    def test_new_findings_and_coverage_change_are_not_called_fixes(self):
        old = report(finding("readme.placeholder"))
        new = report(finding("link.vague_text", "info"), read_files=[])
        text = self.run_cli(old, new)
        self.assertEqual(0, text.returncode, text.stderr)
        self.assertIn("Coverage changed: YES", text.stdout)
        self.assertIn("not proof", text.stdout)
        self.assertNotIn("FIXED", text.stdout)
        self.assertNotIn("README.md", text.stdout)

    def test_all_formats_with_strict_ascii_stdout(self):
        self.before.write_text(json.dumps(report()), encoding="utf-8")
        self.after.write_text(json.dumps(report(read_files=[])), encoding="utf-8")
        # -I ignores PYTHONIOENCODING; configure stdout inside the child instead.
        launcher = (
            "import runpy, sys; "
            "sys.stdout.reconfigure(encoding='ascii', errors='strict'); "
            "runpy.run_path(sys.argv.pop(1), run_name='__main__')"
        )
        for output_format in ("text", "json", "markdown"):
            with self.subTest(output_format=output_format):
                result = subprocess.run(
                    [sys.executable, "-I", "-c", launcher, str(TOOL),
                     str(self.before), str(self.after), "--format", output_format],
                    cwd=self.home, capture_output=True, text=True, encoding="ascii",
                    timeout=20, check=False,
                )
                self.assertEqual(0, result.returncode, result.stderr)
                if output_format == "json":
                    self.assertTrue(json.loads(result.stdout)["coverage_changed"])
                elif output_format == "markdown":
                    self.assertIn("**Coverage changed:** YES", result.stdout)
                else:
                    self.assertIn("Coverage changed: YES", result.stdout)
                self.assertNotIn("README.md", result.stdout)

    def test_coverage_details_name_roles_but_not_file_paths(self):
        old = report()
        new = report(read_files=["README.md", "COPYING.md"])
        new["documents"]["license"] = "COPYING.md"
        result = self.run_cli(old, new, "--format", "json")
        self.assertEqual(0, result.returncode, result.stderr)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["coverage_changed"])
        self.assertEqual(["license"], payload["coverage_details"]["changed_document_roles"])
        self.assertTrue(payload["coverage_details"]["read_files_changed"])
        self.assertEqual(1, payload["coverage_details"]["read_file_count_before"])
        self.assertEqual(2, payload["coverage_details"]["read_file_count_after"])
        self.assertNotIn("COPYING.md", result.stdout)
        self.assertNotIn("README.md", result.stdout)

    def test_equal_count_file_switch_is_reported_without_names(self):
        before = report(read_files=["README.md"])
        after = report(read_files=["LICENSE.md"])
        before["documents"]["license"] = after["documents"]["license"] = "LICENSE.md"
        result = self.run_cli(before, after)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("Coverage changed: YES", result.stdout)
        self.assertIn("Inspected-file selection changed: 1 -> 1 entries", result.stdout)
        self.assertNotIn("LICENSE.md", result.stdout)
        self.assertNotIn("README.md", result.stdout)


    def test_markdown_is_copyable_and_hides_source_paths(self):
        old = report(finding("readme.placeholder"), finding("readme.placeholder"))
        new = report(finding("readme.placeholder"), read_files=["README.md", "LICENSE.md"])
        new["documents"]["license"] = "LICENSE.md"
        result = self.run_cli(old, new, "--format", "markdown")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("## Repository entry-point audit delta", result.stdout)
        self.assertIn("**Audit profile:** public", result.stdout)
        self.assertIn("**Coverage changed:** YES", result.stdout)
        self.assertIn("Changed document roles: license", result.stdout)
        self.assertIn("Inspected-file selection: 1 -> 2 entries (paths withheld).", result.stdout)
        self.assertIn("| warning | 2 | 1 | -1 |", result.stdout)
        self.assertIn("| readme.placeholder | warning | 2 | 1 | -1 |", result.stdout)
        self.assertIn("does not prove a repaired experience", result.stdout)
        self.assertNotIn("README.md", result.stdout)
        self.assertNotIn("LICENSE.md", result.stdout)

    def test_markdown_unchanged_and_profile_mismatch(self):
        same = self.run_cli(report(), report(), "--format", "markdown")
        self.assertEqual(0, same.returncode, same.stderr)
        self.assertIn("**Coverage changed:** no", same.stdout)
        self.assertIn("No rule-count changes.", same.stdout)
        self.assertIn("| error | 0 | 0 | +0 |", same.stdout)
        mismatch = self.run_cli(report(profile="public"), report(profile="private"),
                                "--format", "markdown")
        self.assertEqual(2, mismatch.returncode)
        self.assertEqual("", mismatch.stdout)
        self.assertIn("profiles differ", mismatch.stderr)

    def test_opt_in_increase_thresholds_keep_default_and_output_compatible(self):
        old = report(finding("readme.placeholder"), finding("readme.placeholder"))
        new = report(finding("link.vague_text", "info"))
        for output_format in ("text", "json", "markdown"):
            baseline = self.run_cli(old, new, "--format", output_format)
            self.assertEqual(0, baseline.returncode, baseline.stderr)
            for threshold, expected in (("never", 0), ("error", 0),
                                        ("warning", 0), ("info", 1)):
                with self.subTest(output_format=output_format, threshold=threshold):
                    result = self.run_cli(old, new, "--format", output_format,
                                          "--fail-on-increase", threshold)
                    self.assertEqual(expected, result.returncode, result.stderr)
                    self.assertEqual(baseline.stdout, result.stdout)
                    self.assertEqual("", result.stderr)

    def test_increased_rule_counts_are_not_hidden_by_other_decreases(self):
        old = report(finding("readme.placeholder"), finding("readme.placeholder"))
        new = report(finding("link.broken"))
        for threshold, expected in (("error", 0), ("warning", 1), ("info", 1)):
            with self.subTest(threshold=threshold):
                result = self.run_cli(old, new, "--fail-on-increase", threshold)
                self.assertEqual(expected, result.returncode, result.stderr)
        error = report(finding("readme.missing", "error"))
        result = self.run_cli(old, error, "--fail-on-increase", "error")
        self.assertEqual(1, result.returncode, result.stderr)

    def test_increase_option_does_not_fail_for_decreases_or_replace_validation(self):
        old = report(finding("readme.placeholder"))
        for new in (old, report(), report(read_files=[])):
            with self.subTest(new=new):
                result = self.run_cli(old, new, "--fail-on-increase", "info")
                self.assertEqual(0, result.returncode, result.stderr)
        invalid = self.run_cli(report(profile="private"), report(),
                               "--fail-on-increase", "info")
        self.assertEqual(2, invalid.returncode)
        self.assertEqual("", invalid.stdout)
        self.assertIn("profiles differ", invalid.stderr)

    def test_opt_in_coverage_guard_preserves_complete_output(self):
        old = report()
        changed_role = report()
        changed_role["documents"]["license"] = "COPYING.md"
        changed_readme = report(read_files=["docs/README.md"])
        changed_readme["documents"]["readme"] = "docs/README.md"
        for new, expected in ((report(), 0), (changed_role, 1),
                              (changed_readme, 1),
                              (report(read_files=[]), 1)):
            for output_format in ("text", "json", "markdown"):
                with self.subTest(new=new, output_format=output_format):
                    baseline = self.run_cli(old, new, "--format", output_format)
                    guarded = self.run_cli(old, new, "--format", output_format,
                                           "--fail-on-coverage-change")
                    self.assertEqual(0, baseline.returncode, baseline.stderr)
                    self.assertEqual(expected, guarded.returncode, guarded.stderr)
                    self.assertEqual(baseline.stdout, guarded.stdout)
                    self.assertEqual("", guarded.stderr)

    def test_coverage_guard_composes_with_increase_and_validation(self):
        old = report(finding("readme.placeholder"))
        for new, expected in ((old, 0), (report(), 0),
                              (report(read_files=[]), 1),
                              (report(finding("link.broken")), 1)):
            with self.subTest(new=new):
                result = self.run_cli(old, new, "--fail-on-coverage-change",
                                      "--fail-on-increase", "warning")
                self.assertEqual(expected, result.returncode, result.stderr)
                self.assertTrue(result.stdout)
        invalid = self.run_cli(report(profile="private"), report(),
                               "--fail-on-coverage-change",
                               "--fail-on-increase", "info")
        self.assertEqual(2, invalid.returncode)
        self.assertEqual("", invalid.stdout)
        self.assertIn("profiles differ", invalid.stderr)

    def test_after_signal_detects_remaining_findings_even_when_counts_decrease(self):
        old = report(finding("readme.placeholder"), finding("readme.placeholder"))
        new = report(finding("readme.placeholder"))
        for output_format in ("text", "json", "markdown"):
            baseline = self.run_cli(old, new, "--format", output_format)
            self.assertEqual(0, baseline.returncode, baseline.stderr)
            for threshold, expected in (("never", 0), ("error", 0),
                                        ("warning", 1), ("info", 1)):
                with self.subTest(output_format=output_format, threshold=threshold):
                    result = self.run_cli(old, new, "--format", output_format,
                                          "--fail-on-after", threshold,
                                          "--fail-on-increase", "info")
                    self.assertEqual(expected, result.returncode, result.stderr)
                    self.assertEqual(baseline.stdout, result.stdout)
                    self.assertEqual("", result.stderr)

    def test_after_signal_uses_only_after_report_and_selected_severity(self):
        old = report(finding("readme.missing", "error"))
        for severity in delta.SEVERITIES:
            new = report(finding("readme.example", severity))
            for threshold in ("never", *delta.SEVERITIES):
                with self.subTest(severity=severity, threshold=threshold):
                    expected = int(threshold != "never" and
                                   delta.SEVERITIES.index(severity) <= delta.SEVERITIES.index(threshold))
                    result = self.run_cli(old, new, "--fail-on-after", threshold)
                    self.assertEqual(expected, result.returncode, result.stderr)
        clean = self.run_cli(old, report(), "--fail-on-after", "info")
        self.assertEqual(0, clean.returncode, clean.stderr)

    def test_after_signal_composes_with_other_flags_and_invalid_evidence(self):
        old = report(finding("readme.placeholder"))
        options = ("--fail-on-after", "error", "--fail-on-increase", "info",
                   "--fail-on-coverage-change", "--fail-on-unread-documents")
        for before, after, expected in (
            (old, old, 0),
            (old, report(finding("link.vague_text", "info")), 1),
            (old, report(read_files=[]), 1),
            (report(read_files=[]), report(read_files=[]), 1),
            (report(finding("readme.missing", "error")),
             report(finding("readme.missing", "error")), 1),
        ):
            with self.subTest(before=before, after=after):
                result = self.run_cli(before, after, *options)
                self.assertEqual(expected, result.returncode, result.stderr)
                self.assertTrue(result.stdout)
        invalid = self.run_cli(report(profile="private"), report(), *options)
        self.assertEqual(2, invalid.returncode)
        self.assertEqual("", invalid.stdout)

    def test_unmatched_profiles_rejected(self):
        text = self.run_cli(report(profile="public"), report(profile="private"))
        self.assertEqual(2, text.returncode)
        self.assertIn("profiles differ", text.stderr)

    def test_unsupported_summary_and_boolean_schema_rejected(self):
        cases = [report(finding("readme.title")), report()]
        cases[0]["summary"]["warning"] = 0
        cases[1]["schema_version"] = True
        for case in cases:
            with self.subTest(case=case):
                result = self.run_cli(case, report())
                self.assertEqual(2, result.returncode)
                self.assertEqual("", result.stdout)

    def test_contradictory_coverage_rejected_in_either_report(self):
        duplicate = report(read_files=["README.md", "README.md"])
        unselected = report(read_files=["private/unselected.md"])
        empty_role = report()
        empty_role["documents"]["license"] = ""
        duplicate_role = report()
        duplicate_role["documents"]["contributing"] = "README.md"
        for case in (duplicate, unselected, empty_role, duplicate_role):
            for before, after in ((case, report()), (report(), case)):
                with self.subTest(case=case, before=before):
                    result = self.run_cli(before, after, "--format", "json")
                    self.assertEqual(2, result.returncode, result.stderr)
                    self.assertEqual("", result.stdout)
                    self.assertIn("audited-document coverage", result.stderr)
                    self.assertNotIn("private/unselected.md", result.stderr)
                    self.assertNotIn("README.md", result.stderr)

    def test_selected_but_unread_documents_remain_comparable(self):
        before = report(read_files=[])
        after = report(read_files=["README.md"])
        result = self.run_cli(before, after, "--format", "json")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertTrue(json.loads(result.stdout)["coverage_changed"])

    def test_unread_document_signal_reports_both_sides_even_with_unchanged_coverage(self):
        partial = report(read_files=[])
        partial["documents"]["license"] = "private/COPYING.md"
        partial["read_files"] = ["private/COPYING.md"]
        complete = report()
        absent = report(read_files=[])
        absent["documents"]["readme"] = None
        for before, after, before_roles, after_roles in (
            (partial, partial, ["readme"], ["readme"]),
            (partial, complete, ["readme"], []),
            (complete, partial, [], ["readme"]),
            (complete, complete, [], []),
            (absent, absent, [], []),
        ):
            for output_format in ("text", "json", "markdown"):
                with self.subTest(before=before_roles, after=after_roles, format=output_format):
                    baseline = self.run_cli(before, after, "--format", output_format)
                    guarded = self.run_cli(before, after, "--format", output_format,
                                           "--fail-on-unread-documents")
                    self.assertEqual(0, baseline.returncode, baseline.stderr)
                    self.assertEqual(int(bool(before_roles or after_roles)), guarded.returncode,
                                     guarded.stderr)
                    self.assertEqual(baseline.stdout, guarded.stdout)
                    self.assertEqual("", guarded.stderr)
                    self.assertNotIn("private/COPYING.md", guarded.stdout)
                    self.assertNotIn("README.md", guarded.stdout)
                    if output_format == "json":
                        data = json.loads(guarded.stdout)
                        self.assertEqual(before_roles,
                                         data["coverage_details"]["unread_document_roles_before"])
                        self.assertEqual(after_roles,
                                         data["coverage_details"]["unread_document_roles_after"])
                        if before is after:
                            self.assertFalse(data["coverage_changed"])
                    else:
                        for side, roles in (("before", before_roles), ("after", after_roles)):
                            notice = f"Selected but unread ({side}):"
                            if roles:
                                self.assertIn(notice + " " + ", ".join(roles), guarded.stdout)
                            else:
                                self.assertNotIn(notice, guarded.stdout)

    def test_unread_document_signal_composes_and_keeps_invalid_exit(self):
        complete = report()
        partial = report(read_files=[])
        multi = report(read_files=[])
        multi["documents"]["license"] = "LICENSE.md"
        multi["documents"]["contributing"] = "CONTRIBUTING.md"
        options = ("--format", "json", "--fail-on-unread-documents",
                   "--fail-on-coverage-change", "--fail-on-increase", "warning")
        for before, after, expected in (
            (complete, complete, 0), (partial, partial, 1),
            (complete, report(finding("readme.placeholder")), 1),
            (multi, multi, 1),
        ):
            with self.subTest(before=before, after=after):
                result = self.run_cli(before, after, *options)
                self.assertEqual(expected, result.returncode, result.stderr)
                if before is multi:
                    self.assertEqual(["readme", "license", "contributing"],
                                     json.loads(result.stdout)["coverage_details"]
                                     ["unread_document_roles_before"])
        invalid = report(read_files=["private/unselected.md"])
        result = self.run_cli(invalid, partial, *options)
        self.assertEqual(2, result.returncode, result.stderr)
        self.assertEqual("", result.stdout)
        self.assertNotIn("private/unselected.md", result.stderr)

    def test_duplicate_json_keys_and_oversize_rejected(self):
        self.before.write_text('{"schema_version":1,"schema_version":1}', encoding="utf-8")
        self.after.write_text(json.dumps(report()), encoding="utf-8")
        duplicate = self.invoke()
        self.assertEqual(2, duplicate.returncode)
        self.assertIn("Duplicate JSON object key", duplicate.stderr)
        self.assertNotIn(str(self.home), duplicate.stderr)
        self.before.write_bytes(b"x" * (delta.LIMIT + 1))
        oversized = self.invoke()
        self.assertEqual(2, oversized.returncode)
        self.assertIn("exceeds 1 MiB", oversized.stderr)
        self.assertNotIn(str(self.home), oversized.stderr)

    def test_nonstandard_json_constants_rejected_in_either_report(self):
        valid = json.dumps(report())
        for token in ("NaN", "Infinity", "-Infinity"):
            for selected in (self.before, self.after):
                with self.subTest(token=token, selected=selected.name):
                    self.before.write_text(valid, encoding="utf-8")
                    self.after.write_text(valid, encoding="utf-8")
                    # An ignored extension must still contain syntactically valid JSON.
                    malformed = valid[:-1] + ',"extension":{"values":[' + token + ']} }'
                    selected.write_text(malformed, encoding="utf-8")
                    result = self.invoke("--format", "json")
                    self.assertEqual(2, result.returncode, result.stderr)
                    self.assertEqual("", result.stdout)
                    self.assertIn("Non-standard JSON numeric constant", result.stderr)
                    self.assertNotIn(str(self.home), result.stderr)
                    self.assertNotIn("Traceback", result.stderr)

    def test_valid_extension_strings_and_numbers_remain_accepted(self):
        old = report()
        old["extension"] = ["NaN", "Infinity", "-Infinity", 1.5, -12, True, None]
        result = self.run_cli(old, report(), "--format", "json")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual([], json.loads(result.stdout)["changes"])

    def test_oversized_json_integer_reports_clean_error(self):
        # CPython 3.11+ may reject integers exceeding its decimal digit limit.
        # The parser error must not leak a traceback or exit with code 1.
        max_digits = getattr(sys, "get_int_max_str_digits", lambda: 4300)()
        if max_digits == 0:
            self.skipTest("integer string conversion limit is disabled")
        digits = "9" * max(5000, max_digits + 1)
        oversized_integer = json.dumps(report())[:-1] + ',"unused_number":' + digits + '}'
        self.assertLess(len(oversized_integer), delta.LIMIT)
        self.before.write_text(oversized_integer, encoding="utf-8")
        self.after.write_text(json.dumps(report()), encoding="utf-8")
        result = self.invoke("--format", "json")
        self.assertEqual(2, result.returncode, result.stderr)
        self.assertEqual("", result.stdout)
        self.assertIn("audit_delta:", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_symlink_report_rejected(self):
        self.after.write_text(json.dumps(report()), encoding="utf-8")
        original = self.home / "original.json"
        original.write_text(json.dumps(report()), encoding="utf-8")
        try:
            self.before.symlink_to(original)
        except (NotImplementedError, OSError):
            self.skipTest("symlinks unavailable")
        result = self.invoke()
        self.assertEqual(2, result.returncode)
        self.assertIn("redirected report path or parent", result.stderr)
        self.assertNotIn(str(self.home), result.stderr)

    def test_symlinked_report_parent_rejected(self):
        actual = self.home / "actual"
        actual.mkdir()
        (actual / "before.json").write_text(json.dumps(report()), encoding="utf-8")
        self.after.write_text(json.dumps(report()), encoding="utf-8")
        alias = self.home / "alias"
        try:
            alias.symlink_to(actual, target_is_directory=True)
        except (NotImplementedError, OSError):
            self.skipTest("directory symlinks unavailable")
        self.before = alias / "before.json"
        result = self.invoke()
        self.assertEqual(2, result.returncode, result.stderr)
        self.assertEqual("", result.stdout)
        self.assertIn("redirected report path or parent", result.stderr)
        self.assertNotIn(str(self.home), result.stderr)

    def test_unreadable_report_keeps_generic_path_free_error(self):
        self.after.write_text(json.dumps(report()), encoding="utf-8")
        # There is no before.json; never echo the OS filename in the diagnostic.
        result = self.invoke()
        self.assertEqual(2, result.returncode)
        self.assertIn("before: cannot read a valid UTF-8 JSON report", result.stderr)
        self.assertNotIn(str(self.home), result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_windows_reparse_metadata_rejected_before_read(self):
        self.before.write_text(json.dumps(report()), encoding="utf-8")
        original_lstat = Path.lstat
        # Both unknown non-junction tags and attribute-only reparse points
        # must be rejected for the final file and its lexical ancestors.
        for selected, attributes, tag in (
            (self.before, 0, 0xA00000AB),
            (self.before, 0x400, 0),
            (self.home, 0, 0xA00000AB),
            (self.home, 0x400, 0),
        ):
            with self.subTest(path=selected, attributes=attributes, tag=tag):
                def modified_lstat(path, chosen=selected, flags=attributes, reparse_tag=tag):
                    info = original_lstat(path)
                    if path == chosen:
                        return SimpleNamespace(st_mode=info.st_mode,
                                               st_file_attributes=flags,
                                               st_reparse_tag=reparse_tag)
                    return info

                with (mock.patch.object(delta.stat, "FILE_ATTRIBUTE_REPARSE_POINT",
                                        0x400, create=True),
                      mock.patch.object(Path, "lstat", modified_lstat),
                      mock.patch.object(delta.os, "open",
                                        side_effect=AssertionError("redirect was opened"))):
                    with self.assertRaises(delta.ReportError):
                        delta.load_report(str(self.before), "before")

    def test_real_repo_audit_json_round_trip(self):
        if not AUDIT.is_file():
            self.skipTest("whole repository unavailable outside checkout")
        first, second = self.home / "first", self.home / "second"
        first.mkdir()
        second.mkdir()
        (first / "README.md").write_text("# Project\n\nTBD\n", encoding="utf-8")
        (second / "README.md").write_text("# Project\n\nUsable guide.\n", encoding="utf-8")
        for directory, target in [(first, self.before), (second, self.after)]:
            result = subprocess.run([sys.executable, "-I", str(AUDIT), str(directory),
                                     "--format", "json", "--fail-on", "never"],
                                    cwd=self.home, capture_output=True, text=True, timeout=20)
            self.assertEqual(0, result.returncode, result.stderr)
            target.write_text(result.stdout, encoding="utf-8")
        result = self.invoke("--format", "json")
        self.assertEqual(0, result.returncode, result.stderr)
        changes = json.loads(result.stdout)["changes"]
        self.assertTrue(any(c["rule_id"] == "readme.placeholder" and c["delta"] == -1 for c in changes))


if __name__ == "__main__":
    unittest.main()
