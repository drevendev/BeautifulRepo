"""Review dates in the guides and catalog warn when due, and fail only scheduled runs."""
from __future__ import annotations

import copy
from datetime import date, datetime, timezone
import importlib.util
import json
from pathlib import Path
import stat
from types import SimpleNamespace
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools/review_dates.py"
SPEC = importlib.util.spec_from_file_location("review_dates_under_test", TOOL)
review_dates = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(review_dates)
sys.path.insert(0, str(ROOT / "tools"))
import catalog  # noqa: E402


class ReviewDateTests(unittest.TestCase):
    def repo(self, files: dict[str, str]) -> Path:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        for name, body in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(body, encoding="utf-8")
        return root

    def run_tool(self, root: Path, *args: str):
        return subprocess.run([sys.executable, "-I", str(TOOL), "--root", str(root), *args],
                              capture_output=True, text=True, check=False)

    def test_finds_every_spelling_used_in_the_handbook(self):
        root = self.repo({"guides/a.md": "Reviewed **2026-10-22**:\n\nAs reviewed 2026-10-20, x.\n"
                                         "Both reviewed\n2026-10-23; recheck later.\n",
                          "guides/programs.md": "**Checked: 2026-10-03.** Rules change.\n",
                          "guides/b.md": "Sources rechecked 2026-10-05.\n# v7.0.1 inspected 2026-10-05\n"})
        found = [(path, line, raw) for path, line, _, raw in review_dates.find_review_dates(root)]
        self.assertEqual([("guides/a.md", 1, "2026-10-22"), ("guides/a.md", 3, "2026-10-20"),
                          ("guides/a.md", 5, "2026-10-23"), ("guides/b.md", 1, "2026-10-05"),
                          ("guides/programs.md", 1, "2026-10-03")], found)

    def test_crlf_and_cr_line_endings_preserve_multiline_review_dates(self):
        root = self.repo({"guides/a.md": "placeholder\n"})
        # Binary source reads must retain the old text-mode universal-newline
        # semantics. Windows fixtures written via write_text use CRLF.
        (root / "guides/a.md").write_bytes(
            b"Reviewed **2026-10-22**\r\nboth reviewed\r2026-10-23\r\n"
        )
        found = [(line, raw) for _, line, _, raw in review_dates.find_review_dates(root)]
        self.assertEqual([(1, "2026-10-22"), (3, "2026-10-23")], found)

    def test_examples_in_code_are_not_reviews(self):
        root = self.repo({"guides/a.md": "Write `Reviewed **2026-01-01**` like this.\n\n"
                                         "```text\nChecked: 2026-01-02\n```\n\nReviewed 2026-10-20\n"})
        found = [(line, raw) for _, line, _, raw in review_dates.find_review_dates(root)]
        self.assertEqual([(7, "2026-10-20")], found)

    def test_multiline_backtick_spans_are_not_source_reviews(self):
        # GFM inline code can contain a line ending. Dates inside that code
        # must not trigger false overdue warnings in the scheduled check.
        root = self.repo({"guides/a.md": (
            "Write ``a long literal sample\n"
            "Reviewed 1999-01-01\n"
            "ends with ` inside`` for readers.\n"
            "Also `another literal sample\n"
            "Checked: 1999-01-02` shown.\n"
            "Reviewed 2026-10-27.\n"
        )})
        found = [(line, raw) for _, line, _, raw in review_dates.find_review_dates(root)]
        self.assertEqual([(6, "2026-10-27")], found)
        out = self.run_tool(root, "--today", "2026-10-28", "--fail-on-warning")
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("1 review date(s), 0 due", out.stdout)

    def test_escaped_backtick_does_not_hide_review_across_lines(self):
        # GFM backslash escapes apply outside code spans. One or three
        # preceding slashes escape the backtick, so the later date is prose.
        for slash_count in (1, 3):
            with self.subTest(backslashes=slash_count):
                root = self.repo({"guides/a.md": (
                    "Show " + ("\\" * slash_count) + "` as literal punctuation.\n"
                    "Reviewed 2026-10-27 ` suffix.\n"
                )})
                found = [(line, raw) for _, line, _, raw in review_dates.find_review_dates(root)]
                self.assertEqual([(2, "2026-10-27")], found)
                out = self.run_tool(root, "--today", "2026-10-28", "--fail-on-warning")
                self.assertEqual(0, out.returncode, out.stdout + out.stderr)
                self.assertIn("1 review date(s), 0 due", out.stdout)

    def test_even_backslashes_leave_real_multiline_code_span(self):
        for slash_count in (0, 2):
            with self.subTest(backslashes=slash_count):
                root = self.repo({"guides/a.md": (
                    "Example " + ("\\" * slash_count) + "`literal starts\n"
                    "Reviewed 1999-01-01` and stops.\n"
                    "Reviewed 2026-10-27.\n"
                )})
                found = [(line, raw) for _, line, _, raw in review_dates.find_review_dates(root)]
                self.assertEqual([(3, "2026-10-27")], found)

    def test_escaped_run_prefix_and_code_span_closer(self):
        cases = (
            # The escaped first backtick leaves a one-backtick opener.
            "Example \\``literal\nReviewed 1999-01-01` ends.\n"
            "Reviewed 2026-10-27.\n",
            # Within code spans, a backslash does not escape the closing run.
            "Example `literal \\` ends; Reviewed 2026-10-27.\n",
        )
        for source in cases:
            with self.subTest(source=source):
                root = self.repo({"guides/a.md": source})
                found = [raw for _, _, _, raw in review_dates.find_review_dates(root)]
                self.assertEqual(["2026-10-27"], found)

    def test_inline_backticks_do_not_cross_blank_paragraphs(self):
        root = self.repo({"guides/a.md": (
            "Unmatched ` opening\n\n"
            "Reviewed 2026-10-26 ` still prose.\n"
        )})
        found = [(line, raw) for _, line, _, raw in review_dates.find_review_dates(root)]
        self.assertEqual([(3, "2026-10-26")], found)

    def test_noninitial_numbered_markers_continue_multiline_code_spans(self):
        # GFM cannot interrupt an existing paragraph with 0., 2., or 3);
        # these lines remain part of a multiline inline-code span.
        for marker in ("0.", "2.", "3)"):
            with self.subTest(marker=marker):
                root = self.repo({"guides/a.md": (
                    "This is `a multiline literal\n"
                    f"{marker} Reviewed 1999-01-01\n"
                    "finishing here` in prose.\n"
                    "Reviewed 2026-10-27.\n"
                )})
                found = [(line, raw) for _, line, _, raw in review_dates.find_review_dates(root)]
                self.assertEqual([(4, "2026-10-27")], found)
                out = self.run_tool(root, "--today", "2026-10-28", "--fail-on-warning")
                self.assertEqual(0, out.returncode, out.stdout + out.stderr)

    def test_inline_spans_stop_at_markdown_block_starts(self):
        # GFM parses blocks before inline code; an unclosed backtick in prose
        # cannot consume a source review in a new heading/list/quote block.
        cases = {
            "heading": ("Unmatched ` opener\n# Reviewed 2026-10-20 ` suffix\n", 2),
            "bullet": ("Unmatched ` opener\n- Reviewed 2026-10-20 ` suffix\n", 2),
            "numbered": ("Unmatched ` opener\n1. Reviewed 2026-10-20 ` suffix\n", 2),
            "numbered-paren": ("Unmatched ` opener\n1) Reviewed 2026-10-20 ` suffix\n", 2),
            "blockquote": ("Unmatched ` opener\n> Reviewed 2026-10-20 ` suffix\n", 2),
            "blockquote-unspaced": ("Unmatched ` opener\n>Reviewed 2026-10-20 ` suffix\n", 2),
            "blockquote-unspaced-indented": (
                "Unmatched ` opener\n  >Reviewed 2026-10-20 ` suffix\n", 2),
            "blockquote-nested": ("Unmatched ` opener\n>>Reviewed 2026-10-20 ` suffix\n", 2),
            "thematic": ("Unmatched ` opener\n---\nReviewed 2026-10-20 ` suffix\n", 3),
            "fence": ("Unmatched ` opener\n~~~text\nChecked: 1999-01-01\n~~~\n"
                      "Reviewed 2026-10-20 ` suffix\n", 5),
        }
        for name, (source, line) in cases.items():
            with self.subTest(block=name):
                root = self.repo({"guides/a.md": source})
                found = [(num, raw) for _, num, _, raw in review_dates.find_review_dates(root)]
                self.assertEqual([(line, "2026-10-20")], found)
                result = self.run_tool(root, "--today", "2026-10-28", "--fail-on-warning")
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_gfm_fences_with_longer_closers_and_unclosed_blocks(self):
        source = "\n".join((
            "```text",
            "Reviewed 1999-01-01",
            "````",
            "Reviewed 2026-10-26",
            "~~~~ markdown",
            "Checked: 1999-01-02",
            "~~~~~",
            "Checked: 2026-10-25",
            "`````",
            "Reviewed 1999-01-03",
            "```",  # too short to close the five-backtick fence
            "Reviewed 1999-01-04",
            "``````",
            "Reviewed 2026-10-24",
        )) + "\n"
        root = self.repo({"guides/a.md": source})
        found = [(line, raw) for _, line, _, raw in review_dates.find_review_dates(root)]
        self.assertEqual([(4, "2026-10-26"), (8, "2026-10-25"),
                          (14, "2026-10-24")], found)
        unfinished = self.repo({"guides/a.md": "Reviewed 2026-10-22\n~~~\n"
                                                "Checked: 1999-01-05\n"})
        self.assertEqual(["2026-10-22"],
                         [raw for _, _, _, raw in review_dates.find_review_dates(unfinished)])

    def test_html_comment_blocks_interrupt_multiline_code_pairing(self):
        # A GFM HTML comment at the beginning of a line interrupts prose,
        # even without a blank line. A backtick inside that comment cannot
        # close an unmatched prose opener and conceal a real review date.
        cases = {
            "line-start": (
                "Unmatched ` opener in prose.\n"
                "Reviewed 2026-10-20.\n"
                "<!-- discarded ` Reviewed 1999-01-01 -->\n"
            ),
            "indented": (
                "Unmatched ` opener in prose.\n"
                "Reviewed 2026-10-20.\n"
                "   <!-- discarded ` example -->\n"
            ),
            "multiline": (
                "Unmatched ` opener in prose.\n"
                "Reviewed 2026-10-20.\n"
                "<!-- comment begins\n"
                "discarded ` example\n"
                "-->\n"
            ),
        }
        for name, source in cases.items():
            with self.subTest(comment=name):
                root = self.repo({"guides/a.md": source})
                found = [(line, raw) for _, line, _, raw in review_dates.find_review_dates(root)]
                self.assertEqual([(2, "2026-10-20")], found)
                result = self.run_tool(root, "--today", "2026-10-28", "--fail-on-warning")
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)
                self.assertIn("1 review date(s), 0 due", result.stdout)

    def test_fence_markers_inside_html_comments_do_not_hide_reviews(self):
        for marker in ("```", "~~~text"):
            with self.subTest(marker=marker):
                root = self.repo({"guides/a.md": (
                    "   <!--\n" + marker + "\n-->\n\n"
                    "Reviewed 2099-01-01.\n"
                )})
                found = [(line, raw) for _, line, _, raw in review_dates.find_review_dates(root)]
                self.assertEqual([(5, "2099-01-01")], found)
                result = self.run_tool(root, "--today", "2026-10-28")
                self.assertEqual(1, result.returncode, result.stdout + result.stderr)
                self.assertIn("review date 2099-01-01 is in the future", result.stderr)

    def test_escaped_html_comment_openers_preserve_visible_review_dates(self):
        # GFM escapes ASCII punctuation in prose, not within code spans.
        # An escaped '<' cannot start a real HTML comment.
        cases = (
            ("Example " + "\\" + "<!-- Reviewed 2099-01-01 -->\n"
             "Reviewed 2026-10-20.\n", [(1, "2099-01-01"), (2, "2026-10-20")], 1),
            ("Example " + "\\" * 3 + "<!-- literal marker.\n"
             "Reviewed 2099-01-01.\n", [(2, "2099-01-01")], 1),
            ("Example " + "\\" * 2 + "<!-- Reviewed 2099-01-01 -->\n"
             "Reviewed 2026-10-20.\n", [(2, "2026-10-20")], 0),
            ("<!-- Reviewed 2099-01-01 -->\n"
             "Reviewed 2026-10-20.\n", [(2, "2026-10-20")], 0),
            ("`\\<!-- Reviewed 2099-01-01` \n"
             "Reviewed 2026-10-20.\n", [(2, "2026-10-20")], 0),
        )
        for source, expected, exit_code in cases:
            with self.subTest(source=source):
                root = self.repo({"guides/a.md": source})
                found = [(line, raw) for _, line, _, raw in review_dates.find_review_dates(root)]
                self.assertEqual(expected, found)
                out = self.run_tool(root, "--today", "2026-10-28")
                self.assertEqual(exit_code, out.returncode, out.stdout + out.stderr)
                if exit_code:
                    self.assertIn("review date 2099-01-01 is in the future", out.stderr)

    def test_comment_markers_inside_real_fences_are_inert(self):
        root = self.repo({"guides/a.md": (
            "```text\n<!--\nReviewed 2099-01-01\n```\n\n"
            "Reviewed 2026-10-20.\n"
        )})
        found = [(line, raw) for _, line, _, raw in review_dates.find_review_dates(root)]
        self.assertEqual([(6, "2026-10-20")], found)

    def test_html_comments_do_not_count_as_source_reviews(self):
        source = ("<!-- Reviewed 1999-01-01 --> Reviewed 2026-10-27\n"
                  "<!--\n"
                  "Checked: 1999-01-02 and ` unmatched\n"
                  "--> Checked: 2026-10-26\n"
                  "`<!--` Reviewed 2026-10-25\n"
                  "``<!-- Reviewed 1999-01-03 -->`` Reviewed 2026-10-24\n"
                  "<!-- Reviewed 1999-01-04\n"
                  "Checked: 1999-01-05\n")
        root = self.repo({"guides/a.md": source})
        found = [(line, raw) for _, line, _, raw in review_dates.find_review_dates(root)]
        self.assertEqual([(1, "2026-10-27"), (4, "2026-10-26"),
                          (5, "2026-10-25"), (6, "2026-10-24")], found)

    def test_unmatched_backtick_width_does_not_hide_real_review_date(self):
        source = ("` Reviewed 2026-10-21 ``\n\n"
                  "`` Reviewed 1999-01-01 ` still code `` Reviewed 2026-10-20\n")
        root = self.repo({"guides/a.md": source})
        found = [(line, raw) for _, line, _, raw in review_dates.find_review_dates(root)]
        self.assertEqual([(1, "2026-10-21"), (3, "2026-10-20")], found)

    def test_linked_source_file_is_rejected_before_reading_target(self):
        with tempfile.TemporaryDirectory() as foreign:
            outside = Path(foreign) / "confidential.md"
            outside.write_text("Reviewed 1999-01-01\n", encoding="utf-8")
            root = self.repo({"guides/ordinary.md": "Reviewed 2026-10-22\n"})
            link = root / "guides" / "redirect.md"
            try:
                link.symlink_to(outside)
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f"file links unavailable: {type(exc).__name__}")
            out = self.run_tool(root, "--today", "2026-10-28")
            self.assertEqual(out.returncode, 2, out.stdout + out.stderr)
            self.assertIn("guides/redirect.md: source is not an ordinary file", out.stderr)
            self.assertNotIn("1999-01-01", out.stderr)

    def test_redirected_directory_is_rejected(self):
        with tempfile.TemporaryDirectory() as foreign:
            (Path(foreign) / "source.md").write_text(
                "Reviewed 1999-01-01\n", encoding="utf-8")
            root = self.repo({"CONTRIBUTING.md": "Reviewed 2026-10-22\n"})
            try:
                (root / "guides").symlink_to(foreign, target_is_directory=True)
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f"directory links unavailable: {type(exc).__name__}")
            out = self.run_tool(root, "--today", "2026-10-28")
            self.assertEqual(out.returncode, 2, out.stdout + out.stderr)
            self.assertIn("guides: redirected or non-directory source", out.stderr)
            self.assertNotIn("1999-01-01", out.stderr)

    def test_windows_reparse_file_metadata_is_rejected_before_reading(self):
        root = self.repo({"guides/a.md": "Reviewed 2026-10-22\n"})
        source = root / "guides/a.md"
        # An ordinary st_mode is not enough: third-party reparse tags may
        # redirect regular-looking files on Windows.
        for attributes, tag in ((0x400, 0), (0, 0xA000001D)):
            with self.subTest(attributes=attributes, tag=tag):
                fake = SimpleNamespace(
                    st_mode=stat.S_IFREG | 0o644,
                    st_file_attributes=attributes,
                    st_reparse_tag=tag,
                )
                with mock.patch.object(Path, "lstat", return_value=fake):
                    with mock.patch.object(review_dates.os, "open",
                                           side_effect=AssertionError("read attempted")):
                        with self.assertRaisesRegex(
                            review_dates.ReviewInputError,
                            "guides/a.md: source is not an ordinary file",
                        ):
                            review_dates._source_text(source, "guides/a.md")

    def test_windows_reparse_directory_metadata_is_rejected_before_scan(self):
        root = self.repo({"guides/a.md": "Reviewed 2026-10-22\n"})
        # find_review_dates() resolves --root first; normalize this fixture too
        # because Windows temporary paths may use short or alternate spelling.
        selected = (root / "guides").resolve(strict=True)
        original_lstat = Path.lstat
        for attributes, tag in ((0x400, 0), (0, 0xA000001D)):
            with self.subTest(attributes=attributes, tag=tag):
                def metadata(path, attributes=attributes, tag=tag):
                    info = original_lstat(path)
                    if Path(path) == selected:
                        return SimpleNamespace(
                            st_mode=info.st_mode,
                            st_file_attributes=attributes,
                            st_reparse_tag=tag,
                        )
                    return info

                with mock.patch.object(Path, "lstat", autospec=True,
                                       side_effect=metadata):
                    with mock.patch.object(review_dates.os, "scandir",
                                           side_effect=AssertionError("scan attempted")):
                        with self.assertRaisesRegex(
                            review_dates.ReviewInputError,
                            "guides: redirected or non-directory source",
                        ):
                            review_dates.find_review_dates(root)

    def test_normal_windows_file_metadata_is_not_a_reparse_point(self):
        info = SimpleNamespace(st_mode=stat.S_IFREG | 0o644,
                               st_file_attributes=0, st_reparse_tag=0)
        self.assertFalse(review_dates._is_reparse(info))

    def test_unreadable_selected_directory_is_not_silently_skipped(self):
        root = self.repo({"guides/a.md": "Reviewed 2026-10-22\n",
                          "checklists/a.md": "Reviewed 2026-10-22\n",
                          "tools/README.md": "Reviewed 2026-10-22\n"})
        original_scandir = review_dates.os.scandir
        for directory in ("guides", "checklists", "tools"):
            with self.subTest(directory=directory):
                # find_review_dates resolves the repository root before scanning.
                # Windows temporary-directory paths may have a different
                # canonical spelling, so compare resolved directory identities.
                blocked = (root / directory).resolve(strict=True)
                attempted = []

                def denied(path, blocked=blocked, attempted=attempted):
                    if Path(path).resolve(strict=True) == blocked:
                        attempted.append(True)
                        raise PermissionError("injected enumeration failure")
                    return original_scandir(path)

                with mock.patch.object(review_dates.os, "scandir", side_effect=denied):
                    with self.assertRaisesRegex(
                        review_dates.ReviewInputError,
                        f"{directory}: cannot enumerate source directory"
                    ):
                        review_dates.find_review_dates(root)
                self.assertTrue(attempted, f"{directory}: scandir fault was not exercised")

    def test_source_limit_counts_root_level_documents(self):
        root = self.repo({"guides/a.md": "Reviewed 2026-10-22\n",
                          "CONTRIBUTING.md": "Reviewed 2026-10-22\n",
                          "SECURITY.md": "Reviewed 2026-10-22\n"})
        with mock.patch.object(review_dates, "MAX_SOURCE_FILES", 2):
            with self.assertRaisesRegex(review_dates.ReviewInputError,
                                        "too many source files"):
                review_dates.find_review_dates(root)

    def test_oversized_invalid_and_nul_sources_fail_closed(self):
        cases = (
            ("oversized", b"Reviewed 2026-10-20\n" + b"x" * review_dates.MAX_SOURCE_BYTES),
            ("invalid-utf8", b"Reviewed 2026-10-20\n\xff"),
            ("nul", b"Reviewed 2026-10-20\n\x00"),
        )
        for label, raw in cases:
            with self.subTest(label=label):
                root = self.repo({"guides/a.md": "Reviewed 2026-10-20\n"})
                (root / "guides/a.md").write_bytes(raw)
                out = self.run_tool(root, "--today", "2026-10-28")
                self.assertEqual(out.returncode, 2, out.stdout + out.stderr)
                self.assertIn("ERROR: guides/a.md:", out.stderr)

    def test_thresholds_programs_30_days_everything_else_180(self):
        root = self.repo({"guides/programs.md": "Checked: 2026-10-03\n",
                          "guides/a.md": "Reviewed **2026-10-03**\n"})
        found = review_dates.find_review_dates(root)
        self.assertEqual(([], []), review_dates.check(found, date(2026, 11, 2)))
        _, warnings = review_dates.check(found, date(2026, 11, 3))
        self.assertEqual(1, len(warnings))
        self.assertIn("guides/programs.md:1", warnings[0])
        _, warnings = review_dates.check(found, date(2027, 4, 2))
        self.assertEqual(2, len(warnings))

    def test_future_and_impossible_dates_are_errors(self):
        root = self.repo({"guides/a.md": "Reviewed 2026-02-30\n\nReviewed 2099-01-01\n"})
        errors, _ = review_dates.check(review_dates.find_review_dates(root), date(2026, 10, 23))
        self.assertEqual(2, len(errors))

    def test_warnings_fail_only_with_the_scheduled_flag(self):
        root = self.repo({"guides/a.md": "Reviewed **2026-01-01**\n"})
        plain = self.run_tool(root, "--today", "2026-10-23")
        self.assertEqual(0, plain.returncode, plain.stderr)
        self.assertIn("WARN: guides/a.md:1", plain.stderr)
        strict = self.run_tool(root, "--today", "2026-10-23", "--fail-on-warning")
        self.assertEqual(1, strict.returncode)

    def test_default_cli_date_changes_at_utc_midnight(self):
        root = self.repo({"guides/a.md": "Reviewed 2026-12-03\n"})
        cases = (
            (datetime(2026, 12, 2, 23, 59, tzinfo=timezone.utc), 1),
            (datetime(2026, 12, 3, 0, 0, tzinfo=timezone.utc), 0),
        )
        for instant, expected in cases:
            with self.subTest(instant=instant):
                with mock.patch.object(review_dates, "datetime", wraps=datetime) as clock:
                    clock.now.return_value = instant
                    with mock.patch("builtins.print"):
                        self.assertEqual(expected, review_dates.main(["--root", str(root)]))
                    clock.now.assert_called_once_with(timezone.utc)

    def test_beautifulrepo_dates_are_parseable_and_not_in_the_future(self):
        found = review_dates.find_review_dates(ROOT)
        self.assertGreaterEqual(len(found), 15)
        errors, _ = review_dates.check(found, datetime.now(timezone.utc).date())
        self.assertEqual([], errors)

    def test_scheduled_workflow_fails_on_due_dates_but_pull_requests_do_not(self):
        scheduled = (ROOT / ".github/workflows/pins.yml").read_text(encoding="utf-8")
        pull_requests = (ROOT / ".github/workflows/quality.yml").read_text(encoding="utf-8")
        self.assertIn("run: python tools/catalog.py --fail-on-warning", scheduled)
        self.assertIn("run: python tools/review_dates.py --fail-on-warning", scheduled)
        self.assertNotIn("--fail-on-warning", pull_requests)


class CatalogFailOnWarningTests(unittest.TestCase):
    def test_stale_catalog_fails_only_with_the_flag(self):
        source = json.loads((ROOT / "catalog/resources.json").read_text(encoding="utf-8"))
        data = copy.deepcopy(source)
        for item in data["resources"]:
            item["reviewed_on"] = "2020-01-01"
        with tempfile.TemporaryDirectory() as folder:
            path, view = Path(folder) / "resources.json", Path(folder) / "README.md"
            path.write_text(json.dumps(data), encoding="utf-8")
            args = ["--data", str(path), "--output", str(view)]
            self.assertEqual(0, catalog.main(args + ["--write"]))
            self.assertEqual(0, catalog.main(args))
            self.assertEqual(1, catalog.main(args + ["--fail-on-warning"]))


if __name__ == "__main__":
    unittest.main()
