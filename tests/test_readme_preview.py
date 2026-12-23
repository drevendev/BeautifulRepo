"""Read-only README proposal preview and stale-content guard regressions."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOL = Path(__file__).resolve().parents[1] / "tools" / "readme_preview.py"


class ReadmePreviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.repo = self.tmp / "target repo"
        self.repo.mkdir()
        self.readme = self.repo / "README.md"
        self.proposal = self.tmp / "candidate.md"
        self.readme.write_text("# Example\n\nBefore.\n", encoding="utf-8")
        self.proposal.write_text("# Example\n\nAfter.\n", encoding="utf-8")

    def command(self, *extra):
        return subprocess.run(
            [sys.executable, "-I", str(TOOL), "--root", str(self.repo),
             "--proposal", str(self.proposal), *extra],
            cwd=self.tmp, capture_output=True, text=True, encoding="utf-8", timeout=10,
        )

    def test_diff_hashes_no_target_writes_and_foreign_cwd(self):
        old = self.readme.read_bytes()
        new = self.proposal.read_bytes()
        result = self.command("--expected-sha256", hashlib.sha256(old).hexdigest())
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("--- a/README.md", result.stdout)
        self.assertIn("+++ b/README.md", result.stdout)
        self.assertIn("-Before.", result.stdout)
        self.assertIn("+After.", result.stdout)
        self.assertIn(hashlib.sha256(old).hexdigest(), result.stdout)
        self.assertIn(hashlib.sha256(new).hexdigest(), result.stdout)
        self.assertNotIn(str(self.tmp), result.stdout)
        self.assertEqual(old, self.readme.read_bytes())
        self.assertEqual(new, self.proposal.read_bytes())

    def test_json_preview_preserves_hashes_metadata_diff_and_inputs(self):
        before = b"# Example\r\nBefore\n"
        after = b"\xef\xbb\xbf# Example\nAfter\r\n"
        self.readme.write_bytes(before)
        self.proposal.write_bytes(after)
        result = self.command("--format", "json")
        self.assertEqual(0, result.returncode, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(1, report["schema_version"])
        self.assertEqual("README.md", report["path"])
        self.assertEqual(hashlib.sha256(before).hexdigest(), report["current_sha256"])
        self.assertEqual(hashlib.sha256(after).hexdigest(), report["proposed_sha256"])
        self.assertFalse(report["current_bom"])
        self.assertTrue(report["proposed_bom"])
        self.assertEqual("CRLF+LF", report["current_line_endings"])
        self.assertEqual("CRLF+LF", report["proposed_line_endings"])
        self.assertTrue(report["changed"])
        self.assertIn("\\ CRLF line ending\n", report["diff"])
        default = self.command()
        explicit_text = self.command("--format", "text")
        self.assertEqual(0, default.returncode, default.stderr)
        self.assertEqual(0, explicit_text.returncode, explicit_text.stderr)
        self.assertEqual(default.stdout, explicit_text.stdout)
        self.assertIn(report["diff"], default.stdout)
        self.assertNotIn(str(self.tmp), result.stdout)
        self.assertEqual(before, self.readme.read_bytes())
        self.assertEqual(after, self.proposal.read_bytes())
        self.assertEqual("", result.stderr)

    def test_json_distinguishes_unchanged_bytes_from_bom_only_change(self):
        before = self.readme.read_bytes()
        for candidate, changed in ((before, False), (b"\xef\xbb\xbf" + before, True)):
            with self.subTest(changed=changed):
                self.proposal.write_bytes(candidate)
                result = self.command("--format", "json")
                self.assertEqual(0, result.returncode, result.stderr)
                report = json.loads(result.stdout)
                self.assertEqual(changed, report["changed"])
                self.assertEqual("", report["diff"])
                self.assertEqual(changed, report["proposed_bom"])
                self.assertEqual(before, self.readme.read_bytes())
                self.assertEqual(candidate, self.proposal.read_bytes())

    def test_json_errors_do_not_emit_partial_reports(self):
        for candidate in (b"\xff", b"Unsafe\rtext", b"\x1b[31m"):
            with self.subTest(candidate=candidate):
                self.proposal.write_bytes(candidate)
                result = self.command("--format", "json")
                self.assertEqual(2, result.returncode)
                self.assertEqual("", result.stdout)
        self.proposal.write_bytes(b"# Valid\n")
        stale = self.command("--format", "json", "--expected-sha256", "0" * 64)
        self.assertEqual(2, stale.returncode)
        self.assertEqual("", stale.stdout)

    def test_plain_temp_root_with_dotdot_is_accepted(self):
        # Windows resolves some ordinary temp-path spellings differently.
        # A plain component plus '..' is not a symlink or junction.
        (self.tmp / "ordinary").mkdir()
        self.repo = self.tmp / "ordinary" / ".." / "target repo"
        original = self.readme.read_bytes()
        result = self.command()
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("Proposed unified diff", result.stdout)
        self.assertEqual(original, self.readme.read_bytes())

    def test_same_bytes_has_no_diff(self):
        self.proposal.write_bytes(self.readme.read_bytes())
        result = self.command()
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("No differences.", result.stdout)
        self.assertNotIn("--- a/README.md", result.stdout)

    def test_utf8_bom_is_reported_with_or_without_text_changes(self):
        for old_bom in (b"", b"\xef\xbb\xbf"):
            for new_bom in (b"", b"\xef\xbb\xbf"):
                for edited in (False, True):
                    with self.subTest(old_bom=old_bom, new_bom=new_bom, edited=edited):
                        before = old_bom + b"# Before\n"
                        after = new_bom + (b"# After\n" if edited else b"# Before\n")
                        self.readme.write_bytes(before)
                        self.proposal.write_bytes(after)
                        result = self.command()
                        self.assertEqual(0, result.returncode, result.stderr)
                        old_state = "present" if old_bom else "absent"
                        new_state = "present" if new_bom else "absent"
                        self.assertIn(f"UTF-8 BOM: current={old_state} proposed={new_state}",
                                      result.stdout)
                        self.assertEqual(edited, "+# After" in result.stdout)
                        self.assertEqual(before == after, "No differences." in result.stdout)
                        self.assertIn(hashlib.sha256(before).hexdigest(), result.stdout)
                        self.assertIn(hashlib.sha256(after).hexdigest(), result.stdout)
                        self.assertEqual(before, self.readme.read_bytes())
                        self.assertEqual(after, self.proposal.read_bytes())
                        self.assertEqual("", result.stderr)

    def test_stale_hash_fails_closed_without_diff(self):
        result = self.command("--expected-sha256", "0" * 64)
        self.assertEqual(2, result.returncode)
        self.assertEqual("", result.stdout)
        self.assertIn("changed since", result.stderr)

    def test_bad_hash_is_usage_error(self):
        result = self.command("--expected-sha256", "not-a-hash")
        self.assertEqual(2, result.returncode)
        self.assertEqual("", result.stdout)

    def test_invalid_utf8_and_terminal_control_are_rejected(self):
        for content in (b"\xff", b"# X\n\x1b[31mRed\n", b"# X\x00"):
            with self.subTest(content=content):
                self.proposal.write_bytes(content)
                result = self.command()
                self.assertEqual(2, result.returncode)
                self.assertEqual("", result.stdout)

    def test_hardlinked_target_or_proposal_refuses_external_document(self):
        # A hard link looks like a regular file and bypasses symlink-only checks.
        # Never print outside content as a preview from a target checkout.
        external = self.tmp / "external-not-part-of-checkout.md"
        secret = b"# Outside checkout\n\nSYNTHETIC_PRIVATE_MARKER\n"
        external.write_bytes(secret)
        for source in (self.readme, self.proposal):
            with self.subTest(source=source.name):
                original = source.read_bytes()
                source.unlink()
                try:
                    os.link(external, source)
                except (OSError, NotImplementedError) as exc:
                    source.write_bytes(original)
                    if os.name == "nt":
                        self.skipTest(f"hard-link creation unavailable: {exc}")
                    raise
                try:
                    result = self.command()
                    self.assertEqual(2, result.returncode, result.stderr)
                    self.assertEqual("", result.stdout)
                    self.assertIn("single-linked", result.stderr)
                    self.assertNotIn("SYNTHETIC_PRIVATE_MARKER", result.stderr)
                    self.assertEqual(secret, external.read_bytes())
                finally:
                    source.unlink()
                    source.write_bytes(original)

    def test_bounded_and_missing_input(self):
        self.proposal.write_bytes(b"a" * (256 * 1024 + 1))
        result = self.command()
        self.assertEqual(2, result.returncode)
        self.assertIn("256 KiB", result.stderr)
        self.proposal.unlink()
        self.assertEqual(2, self.command().returncode)

    def test_windows_reparse_metadata_other_than_junction_is_rejected(self):
        # Exercise native Windows metadata shapes without requiring permission to
        # create vendor/cloud reparse points on a CI runner. This is a predicate
        # test, not a claim of actual Windows filesystem integration coverage.
        import runpy
        import stat
        from types import SimpleNamespace

        redirect = runpy.run_path(str(TOOL))["_redirect"]

        def simulated_path(*, attributes=0, tag=0):
            info = SimpleNamespace(st_mode=stat.S_IFDIR,
                                   st_file_attributes=attributes,
                                   st_reparse_tag=tag)
            return SimpleNamespace(lstat=lambda: info)

        self.assertFalse(redirect(simulated_path()))
        self.assertTrue(redirect(simulated_path(attributes=0x400)))
        # Non-junction tag without file attributes still fails closed.
        self.assertTrue(redirect(simulated_path(tag=0xA000001D)))

    def test_symlinked_root_readme_and_proposal_are_rejected(self):
        target = self.tmp / "real.md"
        target.write_text("# Real\n", encoding="utf-8")
        self.proposal.unlink()
        try:
            self.proposal.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        self.assertEqual(2, self.command().returncode)
        self.proposal.unlink()
        self.proposal.write_text("# Proposed\n", encoding="utf-8")
        self.readme.unlink()
        try:
            self.readme.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("README symlinks unavailable")
        self.assertEqual(2, self.command().returncode)
        self.readme.unlink()
        self.readme.write_text("# Original\n", encoding="utf-8")
        linked = self.tmp / "linked"
        try:
            linked.symlink_to(self.repo, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("directory symlinks unavailable")
        self.repo = linked
        self.assertEqual(2, self.command().returncode)

    def test_symlinked_parent_cannot_redirect_preview(self):
        alias_parent = self.tmp / "alias-parent"
        try:
            alias_parent.symlink_to(self.tmp, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("directory symlinks unavailable")
        before = self.readme.read_bytes()
        proposal_before = self.proposal.read_bytes()
        self.repo = alias_parent / "target repo"
        result = self.command()
        self.assertEqual(2, result.returncode, result.stderr)
        self.assertEqual("", result.stdout)
        self.assertIn("redirected parent", result.stderr)
        self.assertEqual(before, self.readme.read_bytes())
        self.assertEqual(proposal_before, self.proposal.read_bytes())

    def test_symlinked_proposal_parent_does_not_disclose_external_text(self):
        physical = self.tmp / "physical-proposals"
        physical.mkdir()
        (physical / "external.md").write_text(
            "# Synthetic\n\nSYNTHETIC_PRIVATE_MARKER\n", encoding="utf-8")
        alias = self.tmp / "proposals-alias"
        try:
            alias.symlink_to(physical, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("directory symlinks unavailable")
        old = self.readme.read_bytes()
        for proposal in (alias / "external.md", alias / ".." / "candidate.md"):
            with self.subTest(proposal=str(proposal)):
                self.proposal = proposal
                result = self.command()
                self.assertEqual(2, result.returncode, result.stderr)
                self.assertEqual("", result.stdout)
                self.assertIn("proposal: symlinked or redirected parent directory", result.stderr)
                self.assertNotIn("SYNTHETIC_PRIVATE_MARKER", result.stderr)
                self.assertEqual(old, self.readme.read_bytes())

    def test_plain_proposal_dotdot_without_redirect_is_accepted(self):
        normal = self.tmp / "normal-proposals"
        normal.mkdir()
        self.proposal = normal / ".." / "candidate.md"
        result = self.command()
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("Proposed unified diff", result.stdout)

    def test_missing_final_newline_and_line_endings_reported(self):
        self.readme.write_bytes(b"# X\r\nBefore")
        self.proposal.write_bytes(b"# X\nAfter\n")
        result = self.command()
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("current=CRLF proposed=LF", result.stdout)
        self.assertIn("No newline at end of file", result.stdout)
        self.assertIn("+After", result.stdout)

    def test_mixed_line_ending_changes_survive_text_mode(self):
        before = b"# Example\r\nSecond\n"
        after = b"# Example\nSecond\r\n"
        self.readme.write_bytes(before)
        self.proposal.write_bytes(after)
        result = self.command()
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("current=CRLF+LF proposed=CRLF+LF", result.stdout)
        self.assertIn(
            "-# Example\n\\ CRLF line ending\n-Second\n"
            "+# Example\n+Second\n\\ CRLF line ending\n",
            result.stdout,
        )
        self.assertIn(hashlib.sha256(before).hexdigest(), result.stdout)
        self.assertIn(hashlib.sha256(after).hexdigest(), result.stdout)
        self.assertEqual(before, self.readme.read_bytes())
        self.assertEqual(after, self.proposal.read_bytes())
        self.assertEqual("", result.stderr)

    def test_crlf_markers_only_annotate_changed_lines(self):
        self.readme.write_bytes(b"# Example\r\nBefore\r\n")
        self.proposal.write_bytes(b"# Example\r\nAfter\r\n")
        result = self.command()
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn(" # Example\n-Before\n\\ CRLF line ending\n"
                      "+After\n\\ CRLF line ending\n", result.stdout)
        self.assertEqual(2, result.stdout.count("\\ CRLF line ending\n"))

    def test_bare_carriage_return_is_rejected_in_both_inputs(self):
        for path in (self.readme, self.proposal):
            with self.subTest(path=path.name):
                before = path.read_bytes()
                path.write_bytes(b"# Example\rHide earlier output\n")
                result = self.command()
                self.assertEqual(2, result.returncode)
                self.assertEqual("", result.stdout)
                self.assertIn("bare carriage return", result.stderr)
                path.write_bytes(before)

    def test_unicode_c1_and_bidi_controls_are_rejected_in_both_inputs(self):
        for ch in ("\u009b", "\u0085", "\u061c", "\u200e", "\u200f", "\u202a", "\u202e", "\u202c", "\u2066", "\u2069"):
            for path in (self.readme, self.proposal):
                with self.subTest(codepoint=hex(ord(ch)), path=path.name):
                    before = path.read_bytes()
                    path.write_text("# Example\n" + ch + "Hidden claim\n", encoding="utf-8")
                    result = self.command()
                    self.assertEqual(2, result.returncode)
                    self.assertEqual("", result.stdout)
                    self.assertIn("display control", result.stderr)
                    path.write_bytes(before)

    def test_invisible_zero_width_controls_are_rejected_in_both_inputs(self):
        # The text looks unchanged in a terminal despite different approved bytes.
        # Script-shaping joiners remain supported for non-Latin README text.
        for ch in ("\u200b", "\u2060", "\ufeff"):
            for path in (self.readme, self.proposal):
                with self.subTest(codepoint=hex(ord(ch)), path=path.name):
                    original = path.read_bytes()
                    path.write_text("# Example\nBefore" + ch + "After\n", encoding="utf-8")
                    result = self.command()
                    self.assertEqual(2, result.returncode)
                    self.assertEqual("", result.stdout)
                    self.assertIn("display control", result.stderr)
                    path.write_bytes(original)

    def test_joiners_needed_by_scripts_remain_supported(self):
        self.proposal.write_text("# Example\n\nक्\u200dष and ک\u200cتاب\n", encoding="utf-8")
        result = self.command()
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("क्\u200dष", result.stdout)
        self.assertIn("ک\u200cتاب", result.stdout)

    def test_unicode_line_separators_cannot_forge_diff_lines(self):
        # splitlines(keepends=True) treats these as newlines even without LF.
        for separator in ("\u2028", "\u2029"):
            for path in (self.readme, self.proposal):
                with self.subTest(codepoint=hex(ord(separator)), path=path.name):
                    original = path.read_bytes()
                    path.write_text("A" + separator + "B\n", encoding="utf-8")
                    result = self.command()
                    self.assertEqual(2, result.returncode)
                    self.assertEqual("", result.stdout)
                    self.assertIn("display control", result.stderr)
                    self.assertNotIn("@@ -1,2 +1,2 @@", result.stdout)
                    self.assertNotIn("No newline at end of file", result.stdout)
                    path.write_bytes(original)

        # A physical LF line really is one diff line, with no invented marker.
        self.readme.write_text("A Пример\n", encoding="utf-8")
        self.proposal.write_text("A Другое\n", encoding="utf-8")
        result = self.command()
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("@@ -1 +1 @@", result.stdout)
        self.assertNotIn("No newline at end of file", result.stdout)

    def test_utf8_output_when_parent_requests_legacy_encoding(self):
        self.proposal.write_text("# Пример\n\nשלום  مرحبا\n", encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-I", str(TOOL), "--root", str(self.repo),
             "--proposal", str(self.proposal)],
            cwd=self.tmp, capture_output=True, text=True, encoding="utf-8",
            env={**os.environ, "PYTHONIOENCODING": "cp1252"}, timeout=10,
        )
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("Пример", result.stdout)
        self.assertIn("مرحبا", result.stdout)

    def test_regular_non_ascii_text_is_allowed(self):
        self.proposal.write_text("# Пример\n\nשלום  مرحبا\n", encoding="utf-8")
        result = self.command()
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("Пример", result.stdout)


if __name__ == "__main__":
    unittest.main()
