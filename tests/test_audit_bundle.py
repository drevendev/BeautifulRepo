"""Black-box regression tests for the three-checker offline audit bundle."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import importlib.util

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "audit_bundle.py"
spec = importlib.util.spec_from_file_location("audit_bundle", TOOL)
bundle = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(bundle)


class AuditBundleTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name) / "fixture"
        self.repo.mkdir()
        self.write("README.md", "# Fixture\n\nRead [the guide](docs/guide.md).\n")
        self.write("docs/guide.md", "# Guide\n")
        self.write("LICENSE", "MIT License\n")
        self.write("CONTRIBUTING.md", "# Contributing\n\nMake a focused pull request.\n")

    def write(self, name, content):
        target = self.repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return target

    def invoke(self, *options, root=None):
        return subprocess.run(
            [sys.executable, "-I", str(TOOL), str(root or self.repo), *options],
            cwd=self.repo, capture_output=True, text=True, encoding="utf-8",
            check=False, timeout=75,
        )

    def test_isolated_entrypoints_do_not_write_bytecode_into_tool_checkout(self):
        # -I isolates imports but does not imply -B. Exercise fresh source
        # copies so pre-existing local caches cannot mask an incidental write.
        with tempfile.TemporaryDirectory() as workspace:
            tools = Path(workspace) / "tools"
            tools.mkdir()
            for name in ("audit_bundle.py", "repo_audit.py", "docs_links.py",
                         "html_navigation.py"):
                shutil.copyfile(ROOT / "tools" / name, tools / name)
            for command in (
                [str(tools / "audit_bundle.py"), str(self.repo), "--format", "json"],
                [str(tools / "html_navigation.py"), "--root", str(self.repo)],
            ):
                with self.subTest(command=command[0]):
                    outcome = subprocess.run(
                        [sys.executable, "-I", *command], cwd=self.repo,
                        capture_output=True, text=True, encoding="utf-8",
                        check=False, timeout=75,
                    )
                    self.assertEqual(0, outcome.returncode, outcome.stderr)
                    self.assertFalse(
                        (tools / "__pycache__").exists(),
                        "Read-only audit must not create a cache in its checkout",
                    )

    def test_healthy_fixture_runs_all_native_checkers_and_has_no_target_writes(self):
        before = {p.relative_to(self.repo).as_posix():
                  hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in self.repo.rglob("*") if p.is_file()}
        result = self.invoke("--format", "json")
        self.assertEqual(0, result.returncode, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(1, payload["schema_version"])
        self.assertEqual(0, payload["exit_code"])
        self.assertEqual(set(bundle.CHECKERS), set(payload["checks"]))
        self.assertTrue(all(value["state"] == "complete"
                            for value in payload["checks"].values()))
        self.assertEqual(0, payload["checks"]["markdown_links"]["exit_code"])
        self.assertEqual(0, payload["checks"]["html_navigation"]["exit_code"])
        after = {p.relative_to(self.repo).as_posix():
                 hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in self.repo.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_one_checker_cli_is_independent_of_unrelated_failures(self):
        self.write("README.md", "# Fixture\n\n[Broken](missing.md)\n")
        for name, expected in (("entry_points", 0),
                               ("markdown_links", 1), ("html_navigation", 1)):
            with self.subTest(checker=name):
                result = self.invoke("--format", "json", "--only", name,
                                     "--fail-on", "never")
                self.assertEqual(expected, result.returncode, result.stderr)
                payload = json.loads(result.stdout)
                self.assertEqual({name}, set(payload["checks"]))
                self.assertEqual(expected, payload["exit_code"])
                self.assertEqual("complete", payload["checks"][name]["state"])

        for format_name in ("text", "html"):
            with self.subTest(format=format_name):
                result = self.invoke("--format", format_name,
                                     "--only", "entry_points")
                self.assertEqual(0, result.returncode, result.stderr)
                self.assertNotIn("markdown_links:", result.stdout)
                self.assertNotIn("html_navigation:", result.stdout)

    def test_one_checker_does_not_invoke_other_checker_modules(self):
        with patch.object(bundle, "check_once", wraps=bundle.check_once) as call:
            report, code = bundle.run_bundle(self.repo, only="entry_points")
        self.assertEqual(0, code)
        self.assertEqual({"entry_points"}, set(report["checks"]))
        self.assertEqual(1, call.call_count)
        self.assertEqual("entry_points", call.call_args.args[0])
        with self.assertRaisesRegex(ValueError, "unknown checker"):
            bundle.run_bundle(self.repo, only="not_a_checker")

    def test_missing_link_reported_by_both_native_link_checkers(self):
        self.write("README.md", "# Fixture\n\n[Broken](missing.md)\n")
        result = self.invoke("--format", "json")
        self.assertEqual(1, result.returncode, result.stderr)
        payload = json.loads(result.stdout)
        for name in ("markdown_links", "html_navigation"):
            self.assertEqual("complete", payload["checks"][name]["state"])
            self.assertEqual(1, payload["checks"][name]["exit_code"])
            self.assertIn("missing.md", "\n".join(payload["checks"][name]["diagnostics"]))
        self.assertEqual(0, payload["checks"]["entry_points"]["exit_code"])

    def test_link_inventory_failures_are_incomplete_not_findings(self):
        root = self.repo.resolve()
        self.write("blocked/hidden.md", "# Hidden\n")
        self.write("lost.md", "# Lost\n")
        self.write("README.md", "# Fixture\n\n[Broken](missing.md)\n")
        scandir, lstat = os.scandir, os.lstat

        def denied(path):
            if path == root / "blocked":
                raise PermissionError("private inventory detail")
            return scandir(path)

        def lost(path, *args, **kwargs):
            if path == root / "lost.md":
                raise FileNotFoundError("private inventory detail")
            return lstat(path, *args, **kwargs)

        for attribute, effect, excluded in (
            ("scandir", denied, "blocked"),
            ("lstat", lost, "lost.md"),
        ):
            with patch.object(os, attribute, side_effect=effect):
                for name in ("markdown_links", "html_navigation"):
                    with self.subTest(failure=attribute, checker=name):
                        report, code = bundle.run_bundle(
                            root, only=name, fail_on="never")
                        self.assertEqual(2, code)
                        self.assertEqual(2, report["exit_code"])
                        self.assertEqual({
                            "state": "incomplete", "exit_code": None,
                            "reason": "checker failed before producing complete evidence",
                        }, report["checks"][name])
                        for render in (bundle.render_text, bundle.render_html):
                            rendered = render(report)
                            self.assertIn("Incomplete", rendered)
                            self.assertNotIn("private inventory detail", rendered)

                        # An explicit exclusion is not an inventory failure.
                        report, code = bundle.run_bundle(
                            root, only=name, exclude=(excluded,), fail_on="never")
                        self.assertEqual(1, code)
                        record = report["checks"][name]
                        self.assertEqual("complete", record["state"])
                        self.assertEqual(1, record["exit_code"])
                        self.assertIn("missing.md", "\n".join(record["diagnostics"]))

    def test_link_read_and_decode_failures_are_incomplete(self):
        root = self.repo.resolve()
        blocked = self.write("blocked.md", "# Blocked\n").resolve()
        self.write("README.md", "# Fixture\n\n[Broken](missing.md)\n")
        original_open = os.open

        def denied(path, *args, **kwargs):
            if path == blocked:
                raise PermissionError("private read detail")
            return original_open(path, *args, **kwargs)

        def assert_incomplete(name):
            report, code = bundle.run_bundle(root, only=name, fail_on="never")
            self.assertEqual(2, code)
            self.assertEqual(2, report["exit_code"])
            self.assertEqual({
                "state": "incomplete", "exit_code": None,
                "reason": "checker failed before producing complete evidence",
            }, report["checks"][name])
            self.assertNotIn("private read detail", json.dumps(report))

        for name in ("markdown_links", "html_navigation"):
            with self.subTest(checker=name, failure="read"):
                with patch.object(os, "open", side_effect=denied):
                    assert_incomplete(name)
                    errors, _, _ = bundle.load_checker(name).check_repo(root)
                    self.assertTrue(any("blocked.md:" in error for error in errors))
                    self.assertTrue(any("missing.md" in error for error in errors))

        blocked.write_bytes(b"\xff")
        for name in ("markdown_links", "html_navigation"):
            with self.subTest(checker=name, failure="decode"):
                assert_incomplete(name)
                report, code = bundle.run_bundle(
                    root, only=name, exclude=("blocked.md",), fail_on="never")
                self.assertEqual(1, code)
                self.assertEqual("complete", report["checks"][name]["state"])
                self.assertTrue(any("missing.md" in error
                                    for error in report["checks"][name]["diagnostics"]))

        # Excluding a source does not exclude it as a required anchor target.
        self.write("README.md", "# Fixture\n\n[Anchor](blocked.md#blocked)\n")
        report, code = bundle.run_bundle(
            root, only="html_navigation", exclude=("blocked.md",))
        self.assertEqual(2, code)
        self.assertEqual("incomplete", report["checks"]["html_navigation"]["state"])

    def test_audit_only_warning_obeys_selected_failure_threshold(self):
        self.write("README.md", "# Fixture\n\nTODO: add a usage example.\n")
        default = self.invoke("--format", "json")
        strict = self.invoke("--format", "json", "--fail-on", "warning")
        never = self.invoke("--format", "json", "--fail-on", "never")
        self.assertEqual(0, default.returncode, default.stderr)
        self.assertEqual(1, strict.returncode, strict.stderr)
        self.assertEqual(0, never.returncode, never.stderr)
        report = json.loads(strict.stdout)["checks"]["entry_points"]["report"]
        self.assertTrue(any(item["rule_id"] == "readme.placeholder" for item in report["findings"]))

    def test_saved_reports_identify_entry_point_failure_threshold(self):
        self.write("README.md", "# Fixture\n\nTODO: add a usage example.\n")
        for threshold, expected in (("error", 0), ("warning", 1), ("never", 0)):
            for format_name in ("json", "text", "html"):
                with self.subTest(threshold=threshold, format=format_name):
                    result = self.invoke("--format", format_name, "--fail-on", threshold)
                    self.assertEqual(expected, result.returncode, result.stderr)
                    if format_name == "json":
                        payload = json.loads(result.stdout)
                        self.assertEqual(threshold, payload["entry_point_threshold"])
                        self.assertEqual(expected, payload["exit_code"])
                    else:
                        self.assertIn(f"Entry-point failure threshold: {threshold}",
                                      result.stdout)
        default = self.invoke("--format", "json")
        self.assertEqual("error", json.loads(default.stdout)["entry_point_threshold"])
        for format_name in ("json", "text", "html"):
            result = self.invoke("--format", format_name, "--only", "markdown_links")
            self.assertEqual(0, result.returncode, result.stderr)
            if format_name == "json":
                self.assertIsNone(json.loads(result.stdout)["entry_point_threshold"])
            else:
                self.assertNotIn("Entry-point failure threshold:", result.stdout)

    def test_incomplete_report_identifies_requested_threshold(self):
        with patch.object(bundle, "check_once", side_effect=RuntimeError("failed")):
            result, code = bundle.run_bundle(self.repo, fail_on="warning")
        self.assertEqual(2, code)
        self.assertEqual("warning", result["entry_point_threshold"])
        for render in (bundle.render_text, bundle.render_html):
            self.assertIn("Entry-point failure threshold: warning", render(result))

    def test_profiles_match_direct_audit_and_preserve_link_checks(self):
        (self.repo / "LICENSE").unlink()
        self.write("README.md", "# Fixture\n\n[Broken](missing.md)\n")
        before = {p.relative_to(self.repo): p.read_bytes()
                  for p in self.repo.rglob("*") if p.is_file()}
        default = self.invoke("--format", "json", "--fail-on", "never")
        explicit = self.invoke("--format", "json", "--fail-on", "never",
                               "--profile", "public")
        self.assertEqual(default.stdout, explicit.stdout)
        self.assertEqual(1, default.returncode)
        self.assertEqual(1, explicit.returncode)
        baseline = json.loads(default.stdout)["checks"]
        for profile in ("public", "private", "internal"):
            with self.subTest(profile=profile):
                result = self.invoke("--format", "json", "--fail-on", "never",
                                     "--profile", profile)
                self.assertEqual(1, result.returncode, result.stderr)
                checks = json.loads(result.stdout)["checks"]
                direct = subprocess.run(
                    [sys.executable, "-I", str(ROOT / "tools" / "repo_audit.py"),
                     str(self.repo), "--profile", profile, "--format", "json",
                     "--fail-on", "never"],
                    cwd=self.repo, capture_output=True, text=True,
                    encoding="utf-8", check=False, timeout=75,
                )
                self.assertEqual(0, direct.returncode, direct.stderr)
                report = checks["entry_points"]["report"]
                self.assertEqual(json.loads(direct.stdout), report)
                findings = {f["rule_id"]: f["severity"] for f in report["findings"]}
                self.assertEqual("warning" if profile == "public" else "info",
                                 findings["license.missing"])
                self.assertEqual(profile != "public", "readme.owner_contact" in findings)
                for name in ("markdown_links", "html_navigation"):
                    self.assertEqual(baseline[name], checks[name])
        after = {p.relative_to(self.repo): p.read_bytes()
                 for p in self.repo.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_nonpublic_profile_is_visible_and_respects_warning_threshold(self):
        (self.repo / "LICENSE").unlink()
        self.write("README.md", "# Fixture\n\n## Owner\n\nExample team.\n")
        for profile in ("private", "internal"):
            with self.subTest(profile=profile):
                for format_name in ("text", "html", "json"):
                    result = self.invoke("--profile", profile, "--format", format_name,
                                         "--only", "entry_points", "--fail-on", "warning")
                    self.assertEqual(0, result.returncode, result.stderr)
                    if format_name == "json":
                        report = json.loads(result.stdout)["checks"]["entry_points"]["report"]
                        self.assertEqual(profile, report["profile"])
                    else:
                        self.assertIn(f"Audit profile: {profile}", result.stdout)
                self.assertEqual(1, self.invoke("--fail-on", "warning").returncode)

    def test_document_candidates_match_direct_audit_without_changing_links(self):
        self.write(".github/README.md", "# Front page\n")
        self.write("README.txt", "Alternative README\n")
        self.write("docs/CONTRIBUTING.md", "# Alternative\n")
        self.write("COPYING", "Alternative license\n")
        self.write("docs/broken.md", "# Broken\n\n[Missing](missing.md)\n")
        for profile in ("public", "private", "internal"):
            with self.subTest(profile=profile):
                options = ("--format", "json", "--profile", profile, "--fail-on", "never")
                baseline = self.invoke(*options)
                enhanced = self.invoke(*options, "--document-candidates")
                self.assertEqual(1, baseline.returncode, baseline.stderr)
                self.assertEqual(baseline.returncode, enhanced.returncode, enhanced.stderr)
                before = json.loads(baseline.stdout)
                after = json.loads(enhanced.stdout)
                report = after["checks"]["entry_points"]["report"]
                direct = subprocess.run(
                    [sys.executable, "-I", str(ROOT / "tools" / "repo_audit.py"),
                     str(self.repo), *options, "--document-candidates"],
                    cwd=self.repo, capture_output=True, text=True, encoding="utf-8",
                    check=False, timeout=75,
                )
                self.assertEqual(0, direct.returncode, direct.stderr)
                self.assertEqual(json.loads(direct.stdout), report)
                self.assertEqual(
                    [".github/README.md", "README.md", "README.txt"],
                    report.pop("document_candidates")["readme"],
                )
                self.assertEqual(before, after)

    def test_document_candidates_require_json_and_entry_point_checker(self):
        for options in (("--format", "text"), ("--format", "html"),
                        ("--format", "json", "--only", "markdown_links"),
                        ("--format", "json", "--only", "html_navigation")):
            with self.subTest(options=options):
                result = self.invoke(*options, "--document-candidates")
                self.assertEqual(2, result.returncode)
                self.assertEqual("", result.stdout)
                self.assertIn("--document-candidates requires", result.stderr)
        with self.assertRaisesRegex(ValueError, "require the entry-point checker"):
            bundle.run_bundle(self.repo, only="html_navigation", document_candidates=True)
        result = self.invoke("--format", "json", "--only", "entry_points",
                             "--document-candidates")
        self.assertEqual(0, result.returncode, result.stderr)
        checks = json.loads(result.stdout)["checks"]
        self.assertEqual({"entry_points"}, set(checks))
        self.assertEqual(["README.md"], checks["entry_points"]["report"]
                         ["document_candidates"]["readme"])

    def test_profile_cannot_be_silently_ignored(self):
        for options in (("--profile", "unknown"),
                        ("--profile", "private", "--only", "markdown_links"),
                        ("--profile", "internal", "--only", "html_navigation")):
            with self.subTest(options=options):
                result = self.invoke("--format", "json", *options)
                self.assertEqual(2, result.returncode)
                self.assertEqual("", result.stdout)
        with self.assertRaisesRegex(ValueError, "unknown audit profile"):
            bundle.run_bundle(self.repo, profile="unknown")
        with self.assertRaisesRegex(ValueError, "require the entry-point checker"):
            bundle.run_bundle(self.repo, only="html_navigation", profile="private")

    def test_repeated_excludes_skip_only_matching_link_sources(self):
        # Imported documentation can contain intentionally unresolved local links.
        self.write("vendor/broken.md", "# Vendored\n\n[No target](missing.md)\n")
        unfiltered = self.invoke("--format", "json")
        self.assertEqual(1, unfiltered.returncode, unfiltered.stderr)
        plain = json.loads(unfiltered.stdout)
        for name in ("markdown_links", "html_navigation"):
            self.assertEqual(1, plain["checks"][name]["exit_code"])
            self.assertEqual(4, plain["checks"][name]["inspected_markdown_files"])

        filtered = self.invoke("--format", "json", "--exclude", "*.unused",
                               "--exclude", "vendor")
        self.assertEqual(0, filtered.returncode, filtered.stderr)
        payload = json.loads(filtered.stdout)
        for name in ("markdown_links", "html_navigation"):
            self.assertEqual(0, payload["checks"][name]["exit_code"])
            self.assertEqual("complete", payload["checks"][name]["state"])
            self.assertEqual(3, payload["checks"][name]["inspected_markdown_files"])
        # Excluding Markdown from link scans does not suppress the entry-point audit.
        self.assertEqual("complete", payload["checks"]["entry_points"]["state"])

    def test_invalid_root_and_symlink_root_fail_without_json_claim(self):
        missing = self.invoke("--format", "json", root=self.repo / "not-found")
        self.assertEqual(2, missing.returncode)
        self.assertEqual("", missing.stdout)
        outside = self.repo.parent / "alias"
        try:
            outside.symlink_to(self.repo, target_is_directory=True)
        except (OSError, NotImplementedError):
            return
        redirected = self.invoke("--format", "json", root=outside)
        self.assertEqual(2, redirected.returncode)
        self.assertEqual("", redirected.stdout)

    def test_symlinked_parent_is_rejected_before_any_checker_reads(self):
        outside = self.repo.parent / "redirect-parent"
        try:
            outside.symlink_to(self.repo.parent, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("directory symlinks unavailable")
        original = (self.repo / "README.md").read_bytes()
        result = self.invoke("--format", "json", root=outside / "fixture")
        self.assertEqual(2, result.returncode, result.stderr)
        self.assertEqual("", result.stdout, "invalid root must not emit a JSON pass")
        self.assertIn("redirected ancestors", result.stderr)
        self.assertEqual(original, (self.repo / "README.md").read_bytes())

    def test_simulated_windows_reparse_parent_is_rejected_before_resolving(self):
        from types import SimpleNamespace

        parent = self.repo.parent
        original_lstat = Path.lstat

        def tagged_lstat(path):
            info = original_lstat(path)
            if path == parent:
                return SimpleNamespace(st_mode=info.st_mode,
                                       st_reparse_tag=0,
                                       st_file_attributes=0x400)
            return info

        with patch.object(bundle.stat, "FILE_ATTRIBUTE_REPARSE_POINT",
                          0x400, create=True):
            with patch.object(Path, "lstat", tagged_lstat):
                with patch.object(
                    Path, "resolve",
                    side_effect=AssertionError("redirected path was resolved")
                ):
                    with self.assertRaisesRegex(ValueError, "redirected ancestors"):
                        bundle.checked_root(str(self.repo))

    def test_ordinary_dotdot_parent_is_still_a_valid_audit_root(self):
        intermediate = self.repo.parent / "ordinary"
        intermediate.mkdir()
        selected = intermediate / ".." / self.repo.name
        result = self.invoke("--format", "json", root=selected)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(0, json.loads(result.stdout)["exit_code"])

    def test_output_overflow_and_checker_failure_are_incomplete(self):
        oversized = {"state": "complete", "exit_code": 0,
                     "diagnostics": ["x" * (bundle.RESULT_LIMIT + 1)]}
        self.assertEqual("incomplete", bundle.bounded(oversized)["state"])
        with patch.object(bundle, "check_once", side_effect=RuntimeError("private diagnostic")):
            result, code = bundle.run_bundle(self.repo)
        self.assertEqual(2, code)
        self.assertEqual(2, result["exit_code"])
        self.assertTrue(all(item["state"] == "incomplete"
                            for item in result["checks"].values()))
        self.assertNotIn("private diagnostic", json.dumps(result))

    def test_incomplete_entry_point_preserves_requested_nonpublic_profile(self):
        public_report = {
            "state": "complete", "exit_code": 0,
            "report": {"schema_version": 1, "findings": [],
                       "summary": {"error": 0, "warning": 0, "info": 0}},
        }
        oversized = {"state": "complete", "exit_code": 0,
                     "report": {"findings": ["x" * (bundle.RESULT_LIMIT + 1)]}}
        for profile in ("private", "internal"):
            for failure in (RuntimeError("private diagnostic"), public_report, oversized):
                with self.subTest(profile=profile, failure=type(failure).__name__):
                    def check(name, *args, failure=failure, **kwargs):
                        if name == "entry_points":
                            if isinstance(failure, Exception):
                                raise failure
                            return failure
                        return {"state": "complete", "exit_code": 0, "diagnostics": [],
                                "checked_destinations": 0, "inspected_markdown_files": 0}
                    with patch.object(bundle, "check_once", side_effect=check):
                        result, code = bundle.run_bundle(self.repo, profile=profile,
                                                         fail_on="never")
                    self.assertEqual(2, code)
                    self.assertEqual(2, result["exit_code"])
                    item = json.loads(json.dumps(result))["checks"]["entry_points"]
                    self.assertEqual("incomplete", item["state"])
                    self.assertIsNone(item["exit_code"])
                    self.assertEqual(profile, item["requested_profile"])
                    self.assertNotIn("report", item)
                    for name in ("markdown_links", "html_navigation"):
                        self.assertEqual("complete", result["checks"][name]["state"])
                        self.assertNotIn("requested_profile", result["checks"][name])
                    for render in (bundle.render_text, bundle.render_html):
                        output = render(result)
                        self.assertIn(f"Requested audit profile: {profile}", output)
                        self.assertNotIn("private diagnostic", output)
        with patch.object(bundle, "check_once", side_effect=RuntimeError("failure")):
            result, code = bundle.run_bundle(self.repo)
        self.assertEqual(2, code)
        self.assertTrue(all("requested_profile" not in item
                            for item in result["checks"].values()))

    def test_invalid_audit_payload_is_not_silently_passed(self):
        with patch.object(bundle, "check_once", return_value={
            "state": "complete", "exit_code": 0, "report": {"schema_version": 1}
        }):
            result, code = bundle.run_bundle(self.repo)
        self.assertEqual(2, code)
        self.assertEqual("incomplete", result["checks"]["entry_points"]["state"])

    def test_text_mode_escapes_terminal_controls_in_filenames_and_diagnostics(self):
        # Reproducible on Windows too: no platform-specific filenames needed.
        report = {
            "schema_version": 1,
            "checks": {
                "entry_points": {
                    "state": "complete", "exit_code": 0,
                    "report": {
                        "findings": [{
                            "path": "README\n\x1b[31m.md", "line": 4,
                            "severity": "warning", "rule_id": "readme.placeholder",
                            "message": "Untrusted\rname", "remediation": "Review\u202e text",
                        }],
                        "summary": {"error": 0, "warning": 1, "info": 0},
                    },
                },
                "markdown_links": {
                    "state": "complete", "exit_code": 1, "checked_destinations": 1,
                    "inspected_markdown_files": 1,
                    "diagnostics": ["docs/a\x1b[2J.md\nFORGED: broken"],
                },
                "html_navigation": {
                    "state": "complete", "exit_code": 0, "checked_destinations": 0,
                    "inspected_markdown_files": 1, "diagnostics": [],
                },
            },
            "exit_code": 1,
            "coverage": "Offline source-level inspection.",
        }
        output = bundle.render_text(report)
        self.assertNotIn("\x1b", output)
        self.assertNotIn("\r", output)
        self.assertNotIn("\u202e", output)
        self.assertIn(r"README\u000a\u001b[31m.md:4", output)
        self.assertIn(r"Untrusted\u000dname", output)
        self.assertIn(r"Review\u202e text", output)
        self.assertIn(r"docs/a\u001b[2J.md\u000aFORGED: broken", output)
        self.assertIn("\n\nmarkdown_links: complete", output)
        self.assertIn("\n\nExit 1: 0=threshold clear", output)
        self.assertEqual("Safe café 😀", bundle._one_terminal_line("Safe café 😀"))

    def test_text_cli_preserves_findings_with_legacy_stdout_encoding(self):
        import io

        self.write("README.md", "# Fixture\n\n[Broken](docs/café-文档.md)\n")
        for encoding, marker in (
            ("cp1252", r"café-\u6587\u6863.md"),
            ("ascii", r"caf\xe9-\u6587\u6863.md"),
            ("utf-8", "café-文档.md"),
        ):
            with self.subTest(encoding=encoding):
                buffer = io.BytesIO()
                with io.TextIOWrapper(buffer, encoding=encoding, errors="strict") as stream:
                    with patch.object(bundle.sys, "stdout", stream):
                        code = bundle.main([str(self.repo), "--fail-on", "never"])
                    stream.flush()
                    output = buffer.getvalue().decode(encoding)
                    self.assertEqual("strict", stream.errors)
                self.assertEqual(1, code)
                self.assertIn(marker, output)
                self.assertIn("Exit 1:", output)

    def test_human_reports_distinguish_selected_unread_and_missing_documents(self):
        selected = self.repo / ".github" / "README.md"
        selected.parent.mkdir()
        selected.write_bytes(b"\\xff")
        (self.repo / "CONTRIBUTING.md").unlink()
        # The valid root README is shadowed by the unreadable selected README.
        for fmt in ("json", "text", "html"):
            with self.subTest(format=fmt):
                outcome = self.invoke("--only", "entry_points", "--fail-on", "never",
                                      "--format", fmt)
                self.assertEqual(0, outcome.returncode, outcome.stderr)
                if fmt == "json":
                    report = json.loads(outcome.stdout)["checks"]["entry_points"]["report"]
                    self.assertEqual(".github/README.md", report["documents"]["readme"])
                    self.assertEqual(["LICENSE"], report["read_files"])
                    self.assertIsNone(report["documents"]["contributing"])
                else:
                    self.assertIn("README: selected but unread", outcome.stdout)
                    self.assertIn(".github/README.md", outcome.stdout)
                    self.assertIn("License: read", outcome.stdout)
                    self.assertIn("Contributing: not selected", outcome.stdout)
                    self.assertNotIn("README: read", outcome.stdout)
        self.assertEqual(b"\\xff", selected.read_bytes())

    def test_html_document_coverage_escapes_paths(self):
        report, _ = bundle.run_bundle(self.repo, only="entry_points")
        native = report["checks"]["entry_points"]["report"]
        native["documents"]["readme"] = "<script>alert(1)</script>"
        native["read_files"] = []
        output = bundle.render_html(report)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", output)
        self.assertNotIn("<script>", output)

    def test_text_output_preserves_specific_rules_and_limitations(self):
        self.write("README.md", "# Fixture\n\nTODO: check this.\n")
        result = self.invoke("--fail-on", "warning")
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertIn("readme.placeholder", result.stdout)
        self.assertIn("source-level", result.stdout)
        self.assertNotIn(str(self.repo), result.stdout)


if __name__ == "__main__":
    unittest.main()
