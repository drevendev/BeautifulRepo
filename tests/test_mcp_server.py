"""No-SDK contract tests for the optional local MCP adapter.

The official MCP client/transport and Claude/Codex host tests are separate
acceptance requirements; these tests do not claim successful host installation.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import inspect
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

MODULE_PATH = Path(__file__).resolve().parents[1] / "integrations" / "mcp_server.py"
SPEC = importlib.util.spec_from_file_location("beautifulrepo_mcp_adapter", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
adapter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(adapter)


class RootBoundaryTests(unittest.TestCase):
    def test_explicit_absolute_root(self):
        with tempfile.TemporaryDirectory() as path:
            root = Path(path).resolve()
            self.assertEqual(adapter.allowed_root(str(root)), root)
            with self.assertRaisesRegex(ValueError, "absolute"):
                adapter.allowed_root(".")

    def test_nonexistent_home_and_filesystem_root_rejected(self):
        with self.assertRaises(ValueError):
            adapter.allowed_root(str(Path.home()))
        with self.assertRaises(ValueError):
            adapter.allowed_root(str(Path(Path.cwd().anchor)))
        with tempfile.TemporaryDirectory() as path:
            with self.assertRaises(ValueError):
                adapter.allowed_root(str(Path(path) / "missing"))

    def test_symlink_parent_cannot_redirect_target(self):
        with tempfile.TemporaryDirectory() as path:
            base = Path(path).resolve()
            real = base / "real"
            real.mkdir()
            alias = base / "alias"
            try:
                alias.symlink_to(real, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks not available")
            with self.assertRaises(ValueError):
                adapter.allowed_root(str(alias))
            nested = real / "nested"
            nested.mkdir()
            with self.assertRaises(ValueError):
                adapter.allowed_root(str(alias / "nested"))


    def test_ordinary_nested_absolute_root_without_canonical_spelling_assumption(self):
        with tempfile.TemporaryDirectory() as path:
            # Exercise lexical parents too, not only a pre-resolved final path.
            root = Path(path) / "normal" / "nested"
            root.mkdir(parents=True)
            self.assertEqual(adapter.allowed_root(str(root)), root.resolve())

    def test_parent_traversal_still_rejected(self):
        with tempfile.TemporaryDirectory() as path:
            base = Path(path).resolve()
            (base / "nested").mkdir()
            with self.assertRaisesRegex(ValueError, "parent traversal"):
                adapter.allowed_root(str(base / "nested" / ".."))

    def test_unknown_windows_reparse_ancestor_is_rejected(self):
        with tempfile.TemporaryDirectory() as path:
            base = Path(path).resolve()
            redirected = base / "reparse-like"
            target = redirected / "repo"
            target.mkdir(parents=True)
            original = adapter.os.lstat

            def tagged(candidate):
                info = original(candidate)
                if Path(candidate) == redirected:
                    return types.SimpleNamespace(st_mode=info.st_mode,
                                                 st_reparse_tag=0xA000001D)
                return info

            with mock.patch.object(adapter.os, "lstat", side_effect=tagged):
                with self.assertRaisesRegex(ValueError, "redirects"):
                    adapter.allowed_root(str(target))

            def attribute_only(candidate):
                info = original(candidate)
                if Path(candidate) == redirected:
                    return types.SimpleNamespace(st_mode=info.st_mode,
                                                 st_file_attributes=0x400)
                return info

            with mock.patch.object(adapter, "REPARSE_ATTRIBUTE", 0x400):
                with mock.patch.object(adapter.os, "lstat", side_effect=attribute_only):
                    with self.assertRaisesRegex(ValueError, "redirects"):
                        adapter.allowed_root(str(target))

    def test_junction_tagged_ancestor_is_rejected(self):
        with tempfile.TemporaryDirectory() as path:
            base = Path(path).resolve()
            ancestor = base / "junction-like"
            root = ancestor / "repo"
            root.mkdir(parents=True)
            real_lstat = adapter.os.lstat

            def with_junction_metadata(candidate):
                info = real_lstat(candidate)
                if Path(candidate) == ancestor:
                    return types.SimpleNamespace(
                        st_mode=info.st_mode,
                        st_reparse_tag=adapter.JUNCTION_TAG,
                    )
                return info

            with mock.patch.object(adapter.os, "lstat", side_effect=with_junction_metadata):
                with self.assertRaisesRegex(ValueError, "redirects"):
                    adapter.allowed_root(str(root))


    @unittest.skipUnless(os.name == "nt", "real Windows junction requires Windows")
    def test_real_windows_junction_ancestor_rejected_before_any_checker(self):
        """Use a real junction, not patched lstat metadata, when supported."""
        with tempfile.TemporaryDirectory() as path:
            base = Path(path).resolve()
            real = base / "real"
            repo = real / "repo"
            repo.mkdir(parents=True)
            document = repo / "README.md"
            document.write_text("# Synthetic fixture\n", encoding="utf-8")
            alias = base / "junction"
            # mklink /J creates a directory junction without requiring a
            # symlink privilege. This is an optional native Windows fixture.
            created = subprocess.run(
                ["cmd.exe", "/d", "/c", "mklink", "/J", str(alias), str(real)],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, check=False,
            )
            if created.returncode != 0:
                self.skipTest("directory junction unavailable on this Windows filesystem")
            try:
                self.assertEqual(
                    getattr(os.lstat(alias), "st_reparse_tag", None),
                    adapter.JUNCTION_TAG,
                    "native test must exercise a real mount-point reparse tag",
                )
                with mock.patch.object(adapter, "_bounded_run") as checker:
                    for candidate in (alias, alias / "repo"):
                        with self.subTest(root=str(candidate)):
                            with self.assertRaises(ValueError):
                                adapter.allowed_root(str(candidate))
                            result = adapter.run_check(candidate, "audit_repository")
                            self.assertEqual(result["state"], "incomplete")
                            self.assertEqual(result["exit_code"], 2)
                    checker.assert_not_called()
                self.assertEqual(document.read_text(encoding="utf-8"), "# Synthetic fixture\n")
            finally:
                # Remove the junction itself, never recurse into its target.
                alias.rmdir()
            self.assertTrue(repo.is_dir())


class CheckerWrapperTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def response(self, key="markdown_links", code=1):
        link = {
            "state": "complete", "exit_code": 1,
            "diagnostics": ["README.md:1: missing docs/setup.md"],
            "checked_destinations": 1, "inspected_markdown_files": 1,
        }
        entry = {
            "state": "complete", "exit_code": 0,
            "report": {"schema_version": 1, "findings": [],
                       "documents": {"readme": None, "license": None, "contributing": None},
                       "read_files": [],
                       "summary": {"error": 0, "warning": 0, "info": 0}},
        }
        payload = {
            "schema_version": 1, "exit_code": code,
            "checks": {key: entry if key == "entry_points" else link},
        }
        return subprocess.CompletedProcess([], code, json.dumps(payload).encode(), b"")

    def test_fixed_command_and_native_diagnostics(self):
        with mock.patch.object(adapter, "_bounded_run",
                               return_value=(1, self.response().stdout, None)) as run:
            report = adapter.run_check(self.root, "check_documentation_links")
        self.assertEqual(report["state"], "complete")
        self.assertEqual(report["exit_code"], 1)
        self.assertIn("docs/setup.md", report["evidence"]["diagnostics"][0])
        args, kwargs = run.call_args
        self.assertEqual(args[0], [
            sys.executable, "-I", "-B", str(adapter.BUNDLE),
            str(self.root), "--format", "json", "--fail-on", "never",
            "--only", "markdown_links",
        ])
        self.assertEqual(kwargs, {})

    def test_nonpublic_profile_is_fixed_and_mismatched_evidence_is_incomplete(self):
        for profile in ("private", "internal"):
            with self.subTest(profile=profile):
                payload = json.loads(self.response("entry_points", 0).stdout)
                payload["checks"]["entry_points"]["report"]["profile"] = profile
                with mock.patch.object(adapter, "_bounded_run", return_value=(
                        0, json.dumps(payload).encode(), None)) as run:
                    result = adapter.run_check(self.root, "audit_repository", profile)
                self.assertEqual(result["state"], "complete")
                self.assertEqual(result["evidence"]["report"]["profile"], profile)
                self.assertEqual(run.call_args.args[0][-2:], ["--profile", profile])
                with mock.patch.object(adapter, "_bounded_run", return_value=(
                        0, self.response("entry_points", 0).stdout, None)):
                    result = adapter.run_check(self.root, "audit_repository", profile)
                self.assertEqual(result["state"], "incomplete")
                self.assertEqual(result["requested_profile"], profile)
                self.assertNotIn("evidence", result)
                with mock.patch.object(adapter, "_bounded_run", return_value=(
                        1, self.response().stdout, None)) as run:
                    result = adapter.run_check(self.root, "check_documentation_links", profile)
                self.assertEqual(result["exit_code"], 1)
                self.assertNotIn("--profile", run.call_args.args[0])

    def test_real_bundle_uses_maintainer_selected_profile(self):
        readme = self.root / "README.md"
        readme.write_text("# Example\n", encoding="utf-8")
        before = readme.read_bytes()
        for profile in ("public", "private", "internal"):
            with self.subTest(profile=profile):
                result = adapter.run_check(self.root, "audit_repository", profile)
                self.assertEqual(result["state"], "complete", result)
                report = result["evidence"]["report"]
                self.assertEqual(report.get("profile", "public"), profile)
                findings = {f["rule_id"]: f["severity"] for f in report["findings"]}
                self.assertEqual(findings["license.missing"],
                                 "warning" if profile == "public" else "info")
                self.assertEqual(findings.get("readme.owner_contact"),
                                 None if profile == "public" else "warning")
        self.assertEqual(readme.read_bytes(), before)

    def test_document_candidates_are_opt_in_and_match_real_bundle(self):
        (self.root / ".github").mkdir()
        for path in (".github/README.md", "README.md"):
            (self.root / path).write_text("# Example\n", encoding="utf-8")
        baseline = adapter.run_check(self.root, "audit_repository", "private")
        result = adapter.run_check(self.root, "audit_repository", "private",
                                   document_candidates=True)
        self.assertEqual(result["state"], "complete", result)
        report = result["evidence"]["report"]
        inventory = report.pop("document_candidates")
        self.assertEqual(inventory, {"readme": [".github/README.md", "README.md"],
                                     "license": [], "contributing": []})
        self.assertEqual(result, baseline)
        for tool in ("check_documentation_links", "check_html_navigation"):
            self.assertEqual(adapter.run_check(self.root, tool, document_candidates=True),
                             adapter.run_check(self.root, tool))

    def test_missing_or_unexpected_candidate_inventory_is_incomplete(self):
        payload = json.loads(self.response("entry_points", 0).stdout)
        report = payload["checks"]["entry_points"]["report"]
        for inventory in (None, {}, {"readme": [False], "license": [], "contributing": []}):
            with self.subTest(inventory=inventory):
                report["document_candidates"] = inventory
                with mock.patch.object(adapter, "_bounded_run", return_value=(
                        0, json.dumps(payload).encode(), None)) as run:
                    result = adapter.run_check(self.root, "audit_repository",
                                               document_candidates=True)
                self.assertEqual(run.call_args.args[0][-1], "--document-candidates")
                self.assertEqual(result["state"], "incomplete")
                self.assertTrue(result["requested_document_candidates"])
                self.assertNotIn("evidence", result)
        with mock.patch.object(adapter, "_bounded_run", return_value=(
                0, self.response("entry_points", 0).stdout, None)):
            result = adapter.run_check(self.root, "audit_repository", document_candidates=True)
        self.assertEqual(result["state"], "incomplete")
        report["document_candidates"] = {"readme": [], "license": [], "contributing": []}
        with mock.patch.object(adapter, "_bounded_run", return_value=(
                0, json.dumps(payload).encode(), None)):
            result = adapter.run_check(self.root, "audit_repository")
        self.assertEqual(result["state"], "incomplete")

    def test_timeout_is_incomplete_not_success(self):
        with mock.patch.object(adapter, "_bounded_run",
                               side_effect=subprocess.TimeoutExpired("audit", 1)):
            report = adapter.run_check(self.root, "audit_repository")
        self.assertEqual(report["state"], "incomplete")
        self.assertEqual(report["exit_code"], 2)

    def test_bundled_incomplete_reason_is_actionable_and_path_free(self):
        for checker_reason in (
                "checker result exceeded the 128-KiB limit",
                "checker failed before producing complete evidence"):
            payload = {
                "schema_version": 1, "exit_code": 2,
                "checks": {"markdown_links": {
                    "state": "incomplete", "exit_code": None,
                    "reason": checker_reason,
                }},
            }
            with self.subTest(checker_reason):
                with mock.patch.object(adapter, "_bounded_run", return_value=(
                        2, json.dumps(payload).encode("utf-8"), None)):
                    result = adapter.run_check(self.root, "check_documentation_links")
                self.assertEqual(result["state"], "incomplete")
                self.assertEqual(result["exit_code"], 2)
                self.assertEqual(result["reason"], checker_reason)
                self.assertNotIn("evidence", result)

    def test_unrecognized_incomplete_reason_is_not_leaked(self):
        payload = {
            "schema_version": 1, "exit_code": 2,
            "checks": {"markdown_links": {
                "state": "incomplete", "exit_code": None,
                "reason": "private/path.md: untrusted message",
            }},
        }
        with mock.patch.object(adapter, "_bounded_run", return_value=(
                2, json.dumps(payload).encode("utf-8"), None)):
            result = adapter.run_check(self.root, "check_documentation_links")
        self.assertEqual(result["state"], "incomplete")
        self.assertNotIn("private/path.md", result["reason"])

    def test_inconsistent_bundle_and_checker_status_is_incomplete(self):
        for bundle_exit, checker_exit, state in (
                (0, 1, "complete"),
                (2, 0, "complete"),
                (2, 1, "complete"),
                (1, None, "incomplete"),
        ):
            payload = {
                "schema_version": 1, "exit_code": bundle_exit,
                "checks": {"markdown_links": {
                    "state": state, "exit_code": checker_exit,
                    "diagnostics": [],
                }},
            }
            with self.subTest((bundle_exit, checker_exit, state)):
                with mock.patch.object(adapter, "_bounded_run", return_value=(
                        bundle_exit, json.dumps(payload).encode("utf-8"), None)):
                    result = adapter.run_check(self.root, "check_documentation_links")
                self.assertEqual(result["state"], "incomplete")
                self.assertEqual(result["exit_code"], 2)
                self.assertNotIn("evidence", result)

    def test_bundle_envelope_requires_exact_integer_fields_and_one_checker(self):
        for code in (0, 1):
            for update in (
                    {"schema_version": True},
                    {"schema_version": 1.0},
                    {"exit_code": bool(code)},
                    {"exit_code": float(code)},
                    {"checks": []},
                    {"checks": {}},
                    {"checks": {"markdown_links": None}},
                    {"extra_checker": True}):
                with self.subTest(code=code, update=update):
                    payload = json.loads(self.response("markdown_links", code).stdout)
                    record = payload["checks"]["markdown_links"]
                    record["exit_code"] = code
                    record["diagnostics"] = record["diagnostics"] if code else []
                    if "extra_checker" in update:
                        payload["checks"]["html_navigation"] = dict(record)
                    else:
                        payload.update(update)
                    with mock.patch.object(adapter, "_bounded_run", return_value=(
                            code, json.dumps(payload).encode(), None)):
                        result = adapter.run_check(self.root, "check_documentation_links")
                    self.assertEqual(result["state"], "incomplete")
                    self.assertEqual(result["exit_code"], 2)
                    self.assertNotIn("evidence", result)

    def test_link_evidence_requires_consistent_diagnostics_and_coverage(self):
        for tool, key in (
                ("check_documentation_links", "markdown_links"),
                ("check_html_navigation", "html_navigation")):
            for code, updates in (
                    (0, {}),
                    (1, {"diagnostics": []}),
                    (1, {"diagnostics": [{}]}),
                    (1, {"diagnostics": [""]}),
                    (1, {"checked_destinations": True}),
                    (1, {"inspected_markdown_files": -1}),
                    (1, {"checked_destinations": None})):
                with self.subTest(tool=tool, code=code, updates=updates):
                    payload = json.loads(self.response(key, code).stdout)
                    record = payload["checks"][key]
                    record["exit_code"] = code
                    record.update(updates)
                    with mock.patch.object(adapter, "_bounded_run", return_value=(
                            code, json.dumps(payload).encode(), None)):
                        result = adapter.run_check(self.root, tool)
                    self.assertEqual(result["state"], "incomplete")
                    self.assertEqual(result["exit_code"], 2)
                    self.assertNotIn("evidence", result)

    def test_link_coverage_can_be_zero_even_with_a_source_diagnostic(self):
        for code, diagnostics in ((0, []), (1, ["README.md: invalid source"])):
            with self.subTest(code=code):
                payload = json.loads(self.response("html_navigation", code).stdout)
                payload["checks"]["html_navigation"].update(
                    exit_code=code, diagnostics=diagnostics,
                    checked_destinations=0, inspected_markdown_files=0)
                with mock.patch.object(adapter, "_bounded_run", return_value=(
                        code, json.dumps(payload).encode(), None)):
                    result = adapter.run_check(self.root, "check_html_navigation")
                self.assertEqual(result["state"], "complete")
                self.assertEqual(result["exit_code"], code)

    def test_entry_report_requires_consistent_severity_totals(self):
        for updates in (
                {"schema_version": True},
                {"schema_version": 2},
                {"summary": {}},
                {"summary": {"error": False, "warning": 0, "info": 0}},
                {"summary": {"error": -1, "warning": 0, "info": 0}},
                {"summary": {"error": 1, "warning": 0, "info": 0}},
                {"findings": [{"severity": "warning"}]},
                {"findings": [{"severity": "unknown"}]},
                {"findings": [{"severity": []}]},
                {"findings": [None]},
                {"findings": None}):
            with self.subTest(updates=updates):
                payload = json.loads(self.response("entry_points", 0).stdout)
                payload["checks"]["entry_points"]["report"].update(updates)
                with mock.patch.object(adapter, "_bounded_run", return_value=(
                        0, json.dumps(payload).encode(), None)):
                    result = adapter.run_check(self.root, "audit_repository")
                self.assertEqual(result["state"], "incomplete")
                self.assertEqual(result["exit_code"], 2)
                self.assertNotIn("evidence", result)

    def test_entry_report_rejects_missing_or_contradictory_coverage(self):
        selected = {"readme": "README.md", "license": None, "contributing": None}
        invalid = (
            {"documents": None}, {"read_files": None},
            {"documents": {}}, {"documents": {**selected, "extra": None}},
            {"documents": {**selected, "readme": True}},
            {"documents": {**selected, "readme": ""}},
            {"documents": {**selected, "license": "README.md"}},
            {"read_files": "README.md"}, {"read_files": [False]},
            {"read_files": [""]}, {"read_files": ["OTHER.md"]},
            {"read_files": ["README.md", "README.md"]},
        )
        for updates in invalid:
            with self.subTest(updates=updates):
                payload = json.loads(self.response("entry_points", 0).stdout)
                report = payload["checks"]["entry_points"]["report"]
                report.update(documents=selected, read_files=["README.md"])
                report.update(updates)
                with mock.patch.object(adapter, "_bounded_run", return_value=(
                        0, json.dumps(payload).encode(), None)):
                    result = adapter.run_check(self.root, "audit_repository")
                self.assertEqual(result["state"], "incomplete")
                self.assertEqual(result["exit_code"], 2)
                self.assertNotIn("evidence", result)
        for missing in ("documents", "read_files"):
            with self.subTest(missing=missing):
                payload = json.loads(self.response("entry_points", 0).stdout)
                del payload["checks"]["entry_points"]["report"][missing]
                with mock.patch.object(adapter, "_bounded_run", return_value=(
                        0, json.dumps(payload).encode(), None)):
                    result = adapter.run_check(self.root, "audit_repository")
                self.assertEqual(result["state"], "incomplete")

    def test_real_unread_selected_document_preserves_native_finding(self):
        readme = self.root / "README.md"
        license_file = self.root / "LICENSE"
        readme.write_bytes(b"# Example\n")
        license_file.write_bytes(b"\xff")
        result = adapter.run_check(self.root, "audit_repository")
        self.assertEqual(result["state"], "complete", result)
        self.assertEqual(result["exit_code"], 0)
        report = result["evidence"]["report"]
        self.assertEqual(report["documents"]["license"], "LICENSE")
        self.assertEqual(report["read_files"], ["README.md"])
        self.assertTrue(any(f["rule_id"] == "document.encoding"
                            and f["path"] == "LICENSE" for f in report["findings"]))
        self.assertEqual(license_file.read_bytes(), b"\xff")

    def test_entry_report_rejects_unusable_findings_even_with_matching_totals(self):
        finding = {"severity": "warning", "rule_id": "license.missing",
                   "path": ".", "line": None, "message": "Missing license",
                   "remediation": "Review rights"}
        variants = []
        for field in ("rule_id", "path", "message", "remediation", "line"):
            missing = dict(finding)
            del missing[field]
            variants.append(missing)
        for field in ("rule_id", "path", "message", "remediation"):
            for value in ("", None, 1):
                variants.append({**finding, field: value})
        for value in (True, 0, -1, "1", 1.0):
            variants.append({**finding, "line": value})
        payload = json.loads(self.response("entry_points", 0).stdout)
        report = payload["checks"]["entry_points"]["report"]
        report["summary"] = {"error": 0, "warning": 1, "info": 0}
        for item in variants:
            with self.subTest(item=item):
                report["findings"] = [item]
                with mock.patch.object(adapter, "_bounded_run", return_value=(
                        0, json.dumps(payload).encode(), None)):
                    result = adapter.run_check(self.root, "audit_repository")
                self.assertEqual(result["state"], "incomplete")
                self.assertEqual(result["exit_code"], 2)
                self.assertNotIn("evidence", result)
        for line in (None, 1, 7):
            with self.subTest(line=line):
                report["findings"] = [{**finding, "line": line}]
                with mock.patch.object(adapter, "_bounded_run", return_value=(
                        0, json.dumps(payload).encode(), None)):
                    result = adapter.run_check(self.root, "audit_repository")
                self.assertEqual(result["state"], "complete")
                self.assertEqual(result["evidence"]["report"], report)

    def test_entry_findings_can_be_complete_with_zero_exit(self):
        payload = json.loads(self.response("entry_points", 0).stdout)
        report = payload["checks"]["entry_points"]["report"]
        report["findings"] = [
            {"severity": "error", "rule_id": "readme.missing", "path": ".",
             "line": None, "message": "Missing README", "remediation": "Add README"},
            {"severity": "warning", "rule_id": "license.missing", "path": ".",
             "line": None, "message": "Missing license", "remediation": "Review rights"},
        ]
        report["summary"] = {"error": 1, "warning": 1, "info": 0}
        with mock.patch.object(adapter, "_bounded_run", return_value=(
                0, json.dumps(payload).encode(), None)):
            result = adapter.run_check(self.root, "audit_repository")
        self.assertEqual(result["state"], "complete")
        self.assertEqual(result["exit_code"], 0)
        self.assertEqual(result["evidence"]["report"], report)

    def test_bad_output_is_incomplete(self):
        with mock.patch.object(adapter, "_bounded_run",
                               return_value=(0, b"garbage", None)):
            report = adapter.run_check(self.root, "check_html_navigation")
        self.assertEqual(report["state"], "incomplete")
        self.assertNotIn("evidence", report)

    def test_large_output_is_incomplete(self):
        reason = "checker output exceeded the bounded response limit"
        with mock.patch.object(adapter, "_bounded_run",
                               return_value=(-9, b"", reason)):
            report = adapter.run_check(self.root, "check_html_navigation")
        self.assertEqual(report["state"], "incomplete")
        self.assertEqual(report["reason"], reason)

    def test_large_stderr_is_incomplete_without_response_bytes(self):
        with mock.patch.object(adapter, "_bounded_run",
                               return_value=(-9, b"", "checker output exceeded the bounded response limit")):
            report = adapter.run_check(self.root, "audit_repository")
        self.assertEqual(report["state"], "incomplete")
        self.assertEqual(report["exit_code"], 2)
        self.assertNotIn("evidence", report)

    def test_rechecks_root_before_every_call(self):
        with mock.patch.object(adapter, "_bounded_run") as run:
            report = adapter.run_check(self.root / "missing", "audit_repository")
        self.assertEqual(report["state"], "incomplete")
        run.assert_not_called()

    def test_oversized_markdown_fails_before_checker_launch(self):
        (self.root / "README.md").write_text("12345678", encoding="utf-8")
        with mock.patch.object(adapter, "MAX_SOURCE_BYTES", 4):
            with mock.patch.object(adapter, "_bounded_run") as run:
                result = adapter.run_check(self.root, "check_documentation_links")
        self.assertEqual(result["state"], "incomplete")
        self.assertEqual(result["exit_code"], 2)
        self.assertEqual(result["reason"], "a Markdown source exceeded the per-file byte limit")
        run.assert_not_called()

    def test_too_many_sources_fails_before_checker_launch(self):
        (self.root / "one.md").write_text("one", encoding="utf-8")
        (self.root / "two.markdown").write_text("two", encoding="utf-8")
        with mock.patch.object(adapter, "MAX_MARKDOWN_SOURCES", 1):
            with mock.patch.object(adapter, "_bounded_run") as run:
                result = adapter.run_check(self.root, "check_html_navigation")
        self.assertEqual(result["state"], "incomplete")
        self.assertEqual(result["reason"], "repository exceeded the Markdown source count limit")
        run.assert_not_called()

    def test_distinct_aggregate_entry_and_deadline_reasons(self):
        (self.root / "one.md").write_text("1234", encoding="utf-8")
        (self.root / "two.md").write_text("5678", encoding="utf-8")
        cases = (
            ("MAX_TOTAL_MARKDOWN_BYTES", 7, "repository exceeded the total Markdown byte limit"),
            ("MAX_WALK_ENTRIES", 1, "repository metadata preflight exceeded its entry limit"),
            ("MAX_PREFLIGHT_SECONDS", -1, "repository metadata preflight exceeded its time limit"),
        )
        for setting, limit, expected in cases:
            with self.subTest(setting=setting):
                with mock.patch.object(adapter, setting, limit):
                    with mock.patch.object(adapter, "_bounded_run") as run:
                        result = adapter.run_check(self.root, "audit_repository")
                        run.assert_not_called()
                self.assertEqual(result["state"], "incomplete")
                self.assertEqual(result["exit_code"], 2)
                self.assertEqual(result["reason"], expected)
                self.assertNotIn("evidence", result)

    def test_outside_markdown_symlink_fails_before_checker_launch(self):
        with tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / "secret.txt"
            target.write_text("synthetic", encoding="utf-8")
            try:
                (self.root / "linked.md").symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("file symlinks not available")
            with mock.patch.object(adapter, "_bounded_run") as run:
                result = adapter.run_check(self.root, "check_documentation_links")
            self.assertEqual(result["state"], "incomplete")
            run.assert_not_called()

    def test_non_markdown_symlink_outside_root_fails_before_every_checker(self):
        with tempfile.TemporaryDirectory() as outside:
            external = Path(outside) / "private.txt"
            external.write_text("synthetic outside content", encoding="utf-8")
            for name in ("LICENSE", "README.rst", "assets/logo.svg"):
                with self.subTest(name=name):
                    alias = self.root / name
                    alias.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        alias.symlink_to(external)
                    except (OSError, NotImplementedError):
                        self.skipTest("file symlinks unavailable")
                    try:
                        with mock.patch.object(adapter, "_bounded_run") as run:
                            for tool_name in adapter.CHECKS:
                                report = adapter.run_check(self.root, tool_name)
                                self.assertEqual(report["state"], "incomplete")
                                self.assertEqual(report["exit_code"], 2)
                            run.assert_not_called()
                        self.assertEqual(external.read_text(encoding="utf-8"),
                                         "synthetic outside content")
                    finally:
                        alias.unlink()

    def test_non_markdown_symlink_to_in_root_file_remains_allowed(self):
        original = self.root / "original.svg"
        original.write_text("<svg></svg>", encoding="utf-8")
        alias = self.root / "image.svg"
        try:
            alias.symlink_to(original)
        except (OSError, NotImplementedError):
            self.skipTest("file symlinks unavailable")
        self.assertIsNone(adapter._source_tree_problem(self.root))

    def test_markdown_alias_target_metadata_is_checked(self):
        # The source walker skips dependency directories, but a Markdown
        # file alias can still resolve to an ordinary file within one.
        target = self.root / "node_modules" / "document.txt"
        target.parent.mkdir()
        target.write_text("# Synthetic document\n", encoding="utf-8")
        alias = self.root / "README.md"
        try:
            alias.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("file symlinks unavailable")
        self.assertIsNone(adapter._source_tree_problem(self.root))
        original_lstat = adapter.os.lstat
        for metadata in (
            {"st_reparse_tag": 0xA000001D},
            {"st_file_attributes": 0x400},
        ):
            with self.subTest(metadata=metadata):
                def tagged(candidate, *args, metadata=metadata, **kwargs):
                    info = original_lstat(candidate, *args, **kwargs)
                    if Path(candidate) == target:
                        return types.SimpleNamespace(
                            st_mode=info.st_mode, st_nlink=info.st_nlink,
                            st_size=info.st_size, **metadata,
                        )
                    return info

                with mock.patch.object(adapter, "REPARSE_ATTRIBUTE", 0x400):
                    with mock.patch.object(adapter.os, "lstat", side_effect=tagged):
                        with mock.patch.object(adapter, "_bounded_run") as run:
                            for tool_name in adapter.CHECKS:
                                result = adapter.run_check(self.root, tool_name)
                                self.assertEqual(result["state"], "incomplete")
                                self.assertEqual(result["exit_code"], 2)
                                self.assertEqual(result["reason"], adapter.PREFLIGHT_REFUSAL)
                                self.assertNotIn("evidence", result)
                            run.assert_not_called()
        self.assertIsNone(adapter._source_tree_problem(self.root))

    def test_non_markdown_directory_symlink_is_refused(self):
        ordinary = self.root / "docs"
        ordinary.mkdir()
        alias = self.root / "linked-docs"
        try:
            alias.symlink_to(ordinary, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("directory symlinks unavailable")
        with mock.patch.object(adapter, "_bounded_run") as run:
            for tool_name in adapter.CHECKS:
                report = adapter.run_check(self.root, tool_name)
                self.assertEqual(report["state"], "incomplete")
                self.assertEqual(report["exit_code"], 2)
            run.assert_not_called()

    def test_hardlinked_outside_markdown_is_refused_by_every_tool(self):
        with tempfile.TemporaryDirectory() as outside:
            original = Path(outside) / "external.md"
            original.write_text("# Synthetic outside file\n", encoding="utf-8")
            linked = self.root / "README.md"
            try:
                os.link(original, linked)
            except OSError:
                self.skipTest("hard links unavailable on this filesystem")
            self.assertGreater(linked.stat().st_nlink, 1)
            self.assertIsNotNone(adapter._source_tree_problem(self.root))
            with mock.patch.object(adapter, "_bounded_run") as run:
                for tool_name in adapter.CHECKS:
                    with self.subTest(tool=tool_name):
                        result = adapter.run_check(self.root, tool_name)
                        self.assertEqual(result["state"], "incomplete")
                        self.assertEqual(result["exit_code"], 2)
                run.assert_not_called()
            # Releasing the outside alias makes the same ordinary file safe.
            original.unlink()
            self.assertEqual(linked.stat().st_nlink, 1)
            self.assertIsNone(adapter._source_tree_problem(self.root))

    def test_non_markdown_hardlinked_entrypoints_are_refused(self):
        with tempfile.TemporaryDirectory() as outside:
            for name in ("LICENSE", "README.rst", "index.html"):
                with self.subTest(name=name):
                    original = Path(outside) / name
                    original.write_text("synthetic outside file", encoding="utf-8")
                    linked = self.root / name
                    try:
                        os.link(original, linked)
                    except OSError:
                        self.skipTest("hard links unavailable on this filesystem")
                    self.assertGreater(linked.stat().st_nlink, 1)
                    with mock.patch.object(adapter, "_bounded_run") as run:
                        for tool_name in adapter.CHECKS:
                            report = adapter.run_check(self.root, tool_name)
                            self.assertEqual(report["state"], "incomplete")
                            self.assertEqual(report["exit_code"], 2)
                        run.assert_not_called()
                    linked.unlink()
                    self.assertEqual(original.stat().st_nlink, 1)
                    self.assertIsNone(adapter._source_tree_problem(self.root))

    def test_non_markdown_special_file_metadata_refused_for_all_tools(self):
        """Even LICENSE without a Markdown suffix must not be a named pipe."""
        source = self.root / "LICENSE"
        source.write_text("Synthetic fixture", encoding="utf-8")
        original_lstat = adapter.os.lstat

        def fake_special(candidate):
            info = original_lstat(candidate)
            if Path(candidate) == source:
                return types.SimpleNamespace(
                    st_mode=0o010000,  # stat.S_IFIFO, including on Windows.
                    st_nlink=1, st_size=0, st_reparse_tag=0,
                )
            return info

        with mock.patch.object(adapter.os, "lstat", side_effect=fake_special):
            with mock.patch.object(adapter, "_bounded_run") as run:
                for tool_name in adapter.CHECKS:
                    with self.subTest(tool=tool_name):
                        report = adapter.run_check(self.root, tool_name)
                        self.assertEqual(report["state"], "incomplete")
                        self.assertEqual(report["exit_code"], 2)
                run.assert_not_called()
        self.assertIsNone(adapter._source_tree_problem(self.root))

    @unittest.skipUnless(hasattr(os, "mkfifo"), "named pipes unavailable")
    def test_native_non_markdown_fifo_refused_before_every_checker(self):
        """Linux/POSIX regression: never open a blocking LICENSE or asset FIFO."""
        for name in ("LICENSE", "README.rst", "assets/logo.svg"):
            with self.subTest(name=name):
                source = self.root / name
                source.parent.mkdir(parents=True, exist_ok=True)
                try:
                    os.mkfifo(source)
                except (OSError, NotImplementedError):
                    self.skipTest("FIFO creation unavailable on this filesystem")
                try:
                    with mock.patch.object(adapter, "_bounded_run") as run:
                        for tool_name in adapter.CHECKS:
                            report = adapter.run_check(self.root, tool_name)
                            self.assertEqual(report["state"], "incomplete")
                            self.assertEqual(report["exit_code"], 2)
                        run.assert_not_called()
                finally:
                    source.unlink()
        self.assertIsNone(adapter._source_tree_problem(self.root))

    def test_ordinary_nested_markdown_passes_preflight(self):
        (self.root / "nested").mkdir()
        (self.root / "nested" / "guide.md").write_text("# Guide\n", encoding="utf-8")
        self.assertIsNone(adapter._source_tree_problem(self.root))

    def test_unknown_windows_reparse_sources_fail_closed(self):
        for kind in ("directory", "ordinary-file"):
            with self.subTest(kind=kind):
                path = self.root / ("redirected" if kind == "directory" else "LICENSE")
                if kind == "directory":
                    path.mkdir()
                    (path / "guide.md").write_text("# synthetic", encoding="utf-8")
                else:
                    path.write_text("synthetic", encoding="utf-8")
                original = adapter.os.lstat

                def tagged(candidate, original=original, path=path):
                    info = original(candidate)
                    if Path(candidate) == path:
                        return types.SimpleNamespace(
                            st_mode=info.st_mode,
                            st_reparse_tag=0xA000001D,
                            st_size=getattr(info, "st_size", 0),
                        )
                    return info

                with mock.patch.object(adapter.os, "lstat", side_effect=tagged):
                    with mock.patch.object(adapter, "_bounded_run") as run:
                        for tool_name in adapter.CHECKS:
                            response = adapter.run_check(self.root, tool_name)
                            self.assertEqual(response["state"], "incomplete")
                            self.assertEqual(response["exit_code"], 2)
                        run.assert_not_called()
                if kind == "directory":
                    (path / "guide.md").unlink()
                    path.rmdir()
                else:
                    path.unlink()

    def test_junction_tagged_directory_fails_closed_before_checker(self):
        redirected = self.root / "junction-like"
        redirected.mkdir()
        (redirected / "oversized.md").write_text("12345678", encoding="utf-8")
        real_lstat = adapter.os.lstat

        def with_junction_metadata(path):
            info = real_lstat(path)
            if Path(path) == redirected:
                return types.SimpleNamespace(
                    st_mode=info.st_mode,
                    st_size=info.st_size,
                    st_reparse_tag=adapter.JUNCTION_TAG,
                )
            return info

        # Simulate NTFS junction metadata without requiring elevated Windows
        # privileges. DirEntry.stat may omit the tag; os.lstat must be used.
        with mock.patch.object(adapter.os, "lstat", side_effect=with_junction_metadata):
            with mock.patch.object(adapter, "_bounded_run") as run:
                for tool_name in adapter.CHECKS:
                    with self.subTest(tool=tool_name):
                        response = adapter.run_check(self.root, tool_name)
                        self.assertEqual(response["state"], "incomplete")
                        self.assertEqual(response["exit_code"], 2)
                run.assert_not_called()

    @unittest.skipUnless(os.name == "nt", "native Windows junction requires Windows")
    def test_real_windows_internal_junction_fails_closed(self):
        with tempfile.TemporaryDirectory() as outside:
            destination = Path(outside).resolve() / "outside"
            destination.mkdir()
            document = destination / "README.md"
            document.write_text("# Outside synthetic fixture\n", encoding="utf-8")
            alias = self.root / "linked-docs"
            created = subprocess.run(
                ["cmd.exe", "/d", "/c", "mklink", "/J", str(alias), str(destination)],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, check=False,
            )
            if created.returncode != 0:
                self.skipTest("native Windows junction unavailable")
            try:
                self.assertEqual(
                    getattr(os.lstat(alias), "st_reparse_tag", None),
                    adapter.JUNCTION_TAG,
                )
                with mock.patch.object(adapter, "_bounded_run") as run:
                    for tool_name in adapter.CHECKS:
                        with self.subTest(tool=tool_name):
                            response = adapter.run_check(self.root, tool_name)
                            self.assertEqual(response["state"], "incomplete")
                            self.assertEqual(response["exit_code"], 2)
                    run.assert_not_called()
                self.assertEqual(
                    document.read_text(encoding="utf-8"),
                    "# Outside synthetic fixture\n",
                )
            finally:
                # Remove only the reparse entry, never its target.
                alias.rmdir()
            self.assertTrue(destination.is_dir())

    def test_real_bundle_reports_broken_link_without_target_edit(self):
        (self.root / "README.md").write_text("# Example\n\n[Guide](docs/missing.md)\n", encoding="utf-8")
        before = (self.root / "README.md").read_bytes()
        report = adapter.run_check(self.root, "check_documentation_links")
        self.assertEqual(report["state"], "complete", report)
        self.assertEqual(report["exit_code"], 1)
        self.assertTrue(any("missing" in str(item).lower()
                            for item in report["evidence"]["diagnostics"]), report)
        self.assertEqual((self.root / "README.md").read_bytes(), before)


class BoundedCaptureTests(unittest.TestCase):
    def test_short_stdout_and_stderr_are_drained(self):
        code, output, reason = adapter._bounded_run([
            sys.executable, "-I", "-c",
            "import os; os.write(1, b'hello'); os.write(2, b'diagnostic')",
        ])
        self.assertEqual((code, output, reason), (0, b"hello", None))

    def test_noisy_stdout_is_killed_before_end_of_sleep(self):
        code, output, reason = adapter._bounded_run([
            sys.executable, "-I", "-c",
            "import os,time; os.write(1, b'x' * 1048576); time.sleep(5)",
        ])
        self.assertIsNotNone(code)
        self.assertEqual(output, b"")
        self.assertEqual(reason, "checker output exceeded the bounded response limit")

    def test_noisy_stderr_is_killed_before_end_of_sleep(self):
        code, output, reason = adapter._bounded_run([
            sys.executable, "-I", "-c",
            "import os,time; os.write(2, b'x' * 1048576); time.sleep(5)",
        ])
        self.assertIsNotNone(code)
        self.assertEqual(output, b"")
        self.assertEqual(reason, "checker output exceeded the bounded response limit")

    def test_real_process_timeout(self):
        with mock.patch.object(adapter, "TIMEOUT_SECONDS", 0.1):
            with self.assertRaises(subprocess.TimeoutExpired):
                adapter._bounded_run([
                    sys.executable, "-I", "-c", "import time; time.sleep(5)",
                ])


class PreflightCommandTests(unittest.TestCase):
    def invoke(self, root):
        stdout, stderr = io.StringIO(), io.StringIO()
        with (contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr),
              mock.patch.object(adapter, "make_server") as server,
              mock.patch.object(adapter, "_bounded_run") as checker):
            code = adapter.main(["--root", str(root), "--preflight-only"])
            server.assert_not_called()
            checker.assert_not_called()
        return code, stdout.getvalue(), stderr.getvalue()

    def test_healthy_metadata_passes_without_sdk_or_checker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            readme = root / "README.md"
            # Broken links are intentionally not evaluated by this command.
            before = b"# Example\n\n[Missing](missing.md)\n"
            readme.write_bytes(before)
            with mock.patch.object(Path, "read_text", side_effect=AssertionError("read content")):
                code, stdout, stderr = self.invoke(root)
            self.assertEqual(code, 0)
            self.assertIn("metadata only; SDK and host not tested", stdout)
            self.assertEqual(stderr, "")
            self.assertEqual(readme.read_bytes(), before)

    def test_oversized_source_is_incomplete_without_disclosing_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "private-name.md").write_bytes(b"12345")
            with mock.patch.object(adapter, "MAX_SOURCE_BYTES", 4):
                code, stdout, stderr = self.invoke(root)
            self.assertEqual(code, 2)
            self.assertEqual(stdout, "")
            self.assertIn("per-file byte limit", stderr)
            self.assertNotIn("private-name", stderr)
            self.assertNotIn(str(root), stderr)

    def test_missing_root_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, stdout, stderr = self.invoke(Path(tmp).resolve() / "missing")
            self.assertEqual(code, 2)
            self.assertEqual(stdout, "")
            self.assertIn("allowed root", stderr)


class OfflineToolPreviewTests(unittest.TestCase):
    def invoke(self, root, tool, profile="public"):
        stdout, stderr = io.StringIO(), io.StringIO()
        with (contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr),
              mock.patch.object(adapter, "make_server") as server):
            code = adapter.main(["--root", str(root), "--check-only", tool,
                                 "--profile", profile])
            server.assert_not_called()
        self.assertEqual(stderr.getvalue(), "")
        return code, json.loads(stdout.getvalue())

    def test_preview_matches_actual_tool_evidence_and_preserves_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            readme = root / "README.md"
            for before, markdown_exit in (
                    (b"# Example\n", 0),
                    (b"# Example\n\n[Missing](missing.md)\n", 1)):
                readme.write_bytes(before)
                for tool in adapter.CHECKS:
                    with self.subTest(tool=tool, markdown_exit=markdown_exit):
                        code, report = self.invoke(root, tool, "private")
                        self.assertEqual(report, adapter.run_check(root, tool, "private"))
                        self.assertEqual(report["state"], "complete")
                        self.assertEqual(code, 0 if tool ==
                                         "audit_repository" else markdown_exit)
                        if tool == "audit_repository":
                            self.assertEqual(report["evidence"]["report"]["profile"],
                                             "private")
                self.assertEqual(readme.read_bytes(), before)
                self.assertEqual(list(root.iterdir()), [readme])

    def test_preview_refusal_is_structured_without_checker_or_host(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            with mock.patch.object(adapter, "_bounded_run") as checker:
                code, report = self.invoke(root / "missing", "audit_repository", "internal")
                self.assertEqual(code, 2)
                self.assertEqual(report["state"], "incomplete")
                self.assertEqual(report["requested_profile"], "internal")
                self.assertNotIn("evidence", report)
                self.assertNotIn(str(root), json.dumps(report))
                checker.assert_not_called()

    def test_candidate_preview_and_suite_match_and_reject_irrelevant_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "README.md").write_text("# Example\n", encoding="utf-8")
            for mode in (["--check-only", "audit_repository"], ["--check-all"]):
                stdout = io.StringIO()
                with contextlib.redirect_stdout(stdout):
                    code = adapter.main(["--root", str(root), "--document-candidates", *mode])
                self.assertEqual(code, 0)
                report = json.loads(stdout.getvalue())
                if mode == ["--check-all"]:
                    report = report["results"]["audit_repository"]
                self.assertEqual(report, adapter.run_check(root, "audit_repository",
                                                           document_candidates=True))
            for mode in (["--preflight-only"], ["--check-only", "check_documentation_links"],
                         ["--check-only", "check_html_navigation"]):
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                    adapter.main(["--root", str(root), "--document-candidates", *mode])
                self.assertEqual(exc.exception.code, 2)

    def test_preview_and_metadata_only_are_mutually_exclusive(self):
        with (contextlib.redirect_stderr(io.StringIO()),
              mock.patch.object(adapter, "make_server") as server,
              mock.patch.object(adapter, "run_check") as checker):
            with self.assertRaises(SystemExit) as exc:
                adapter.main(["--root", ".", "--preflight-only",
                              "--check-only", "audit_repository"])
            self.assertEqual(exc.exception.code, 2)
            server.assert_not_called()
            checker.assert_not_called()



class OfflineToolSuiteTests(unittest.TestCase):
    def invoke(self, root, profile="public"):
        stdout, stderr = io.StringIO(), io.StringIO()
        with (contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr),
              mock.patch.object(adapter, "make_server") as server):
            code = adapter.main(["--root", str(root), "--check-all", "--profile", profile])
            server.assert_not_called()
        self.assertEqual(stderr.getvalue(), "")
        return code, json.loads(stdout.getvalue())

    def test_suite_matches_individual_tools_with_real_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            readme = root / "README.md"
            for before, expected_exit in (
                    (b"# Example\n", 0),
                    (b"# Example\n\n[Missing](missing.md)\n", 1)):
                readme.write_bytes(before)
                with self.subTest(expected_exit=expected_exit):
                    code, report = self.invoke(root, "internal")
                    expected = {name: adapter.run_check(root, name, "internal")
                                for name in adapter.CHECKS}
                    self.assertEqual(report, {
                        "schema_version": 1, "requested_profile": "internal",
                        "exit_code": expected_exit, "results": expected,
                    })
                    self.assertEqual(code, expected_exit)
                    self.assertEqual(readme.read_bytes(), before)
                    self.assertEqual(list(root.iterdir()), [readme])

    def test_incomplete_precedes_diagnostics_without_stopping_other_tools(self):
        names = list(adapter.CHECKS)
        results = [
            {"state": "incomplete", "exit_code": 2},
            {"state": "complete", "exit_code": 1},
            {"state": "complete", "exit_code": 0},
        ]
        with mock.patch.object(adapter, "run_check", side_effect=results) as checker:
            code, report = self.invoke(Path("unused"), "private")
        self.assertEqual(code, 2)
        self.assertEqual(report["exit_code"], 2)
        self.assertEqual(report["results"], dict(zip(names, results, strict=True)))
        self.assertEqual(checker.call_args_list, [
            mock.call(Path("unused"), name, "private", document_candidates=False)
            for name in names
        ])

    def test_refused_root_keeps_all_three_incomplete_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp).resolve() / "missing"
            with mock.patch.object(adapter, "_bounded_run") as checker:
                code, report = self.invoke(missing)
            checker.assert_not_called()
            self.assertEqual(code, 2)
            self.assertEqual(set(report["results"]), set(adapter.CHECKS))
            for result in report["results"].values():
                self.assertEqual(result["state"], "incomplete")
                self.assertEqual(result["exit_code"], 2)
                self.assertNotIn("evidence", result)
            self.assertNotIn(str(missing), json.dumps(report))

    def test_suite_mode_is_mutually_exclusive(self):
        for extra in (["--preflight-only"], ["--check-only", "audit_repository"]):
            with (self.subTest(extra=extra), contextlib.redirect_stderr(io.StringIO()),
                  mock.patch.object(adapter, "run_check") as checker,
                  mock.patch.object(adapter, "make_server") as server):
                with self.assertRaises(SystemExit) as exc:
                    adapter.main(["--root", ".", "--check-all", *extra])
                self.assertEqual(exc.exception.code, 2)
                checker.assert_not_called()
                server.assert_not_called()


class ToolSurfaceTests(unittest.TestCase):
    def test_three_argument_free_read_only_tools_are_registered(self):
        registrations = {}
        annotations_by_tool = {}
        resources = {}
        prompts = {}
        class FakeServer:
            def __init__(self, name):
                self.name = name
            def tool(self, *, annotations):
                def register(func):
                    registrations[func.__name__] = func
                    annotations_by_tool[func.__name__] = annotations
                    return func
                return register
            def prompt(self):
                def register(func):
                    prompts[func.__name__] = func
                    return func
                return register
            def resource(self, uri, *, mime_type):
                def register(func):
                    resources[uri] = (mime_type, func)
                    return func
                return register

        with mock.patch.dict(sys.modules, {
            "mcp": types.ModuleType("mcp"),
            "mcp.server": types.ModuleType("mcp.server"),
            "mcp.types": types.ModuleType("mcp.types"),
        }):
            sys.modules["mcp.server"].MCPServer = FakeServer
            sys.modules["mcp.types"].ToolAnnotations = types.SimpleNamespace
            with tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp)
                (target / "checklists").mkdir()
                decoy = target / "checklists" / "first-success.md"
                decoy.write_text("Synthetic target decoy.", encoding="utf-8")
                server = adapter.make_server(target, "internal")
                with mock.patch.object(adapter, "run_check") as checker:
                    registrations["audit_repository"]()
                    checker.assert_called_once_with(target, "audit_repository", "internal",
                                                    document_candidates=False)
                adapter.make_server(target, "internal", document_candidates=True)
                with mock.patch.object(adapter, "run_check") as checker:
                    registrations["audit_repository"]()
                    checker.assert_called_once_with(target, "audit_repository", "internal",
                                                    document_candidates=True)
                    registrations["check_documentation_links"]()
                    self.assertEqual(checker.call_args, mock.call(target, "check_documentation_links"))
                self.assertEqual(set(annotations_by_tool), set(adapter.CHECKS))
                for name, hints in annotations_by_tool.items():
                    with self.subTest(tool=name):
                        self.assertEqual(vars(hints), {
                            "read_only_hint": True, "open_world_hint": False,
                        })
                self.assertEqual(set(resources), {"beautifulrepo://checklists/first-success"})
                mime_type, reader = resources["beautifulrepo://checklists/first-success"]
                self.assertEqual(mime_type, "text/markdown")
                self.assertEqual(len(inspect.signature(reader).parameters), 0)
                expected = (MODULE_PATH.parents[1] / "checklists" / "first-success.md").read_text(
                    encoding="utf-8"
                )
                self.assertEqual(reader(), expected)
                self.assertEqual(decoy.read_text(encoding="utf-8"), "Synthetic target decoy.")
            self.assertEqual(reader(), expected)  # Resource does not depend on target existence.
        self.assertEqual(set(prompts), {"review_repository_readiness"})
        render = prompts["review_repository_readiness"]
        self.assertEqual(len(inspect.signature(render).parameters), 0)
        # Rendering a prompt after the target disappeared must not run a checker.
        with mock.patch.object(adapter, "run_check") as checker:
            prompt = render()
            checker.assert_not_called()
        for name in adapter.CHECKS:
            self.assertIn(name, prompt)
        self.assertIn("incomplete evidence is not a pass", prompt)
        self.assertIn("Do not edit files", prompt)
        self.assertIn("observed profile when present", prompt)
        self.assertIn("distinguish the requested profile from a result", prompt)
        self.assertIn("selected documents from successfully read files", prompt)
        self.assertIn("report selected but unread documents", prompt)
        self.assertIn("Do not infer repository visibility", prompt)
        self.assertIn("confidential details before sharing", prompt)
        self.assertNotIn(str(target), prompt)
        self.assertIsInstance(server, FakeServer)
        self.assertEqual(set(registrations), set(adapter.CHECKS))
        for func in registrations.values():
            self.assertEqual(len(inspect.signature(func).parameters), 0)


if __name__ == "__main__":
    unittest.main()
