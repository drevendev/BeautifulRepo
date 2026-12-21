"""Black-box and schema regressions for the curated collection example."""
from __future__ import annotations

from datetime import date
import importlib.util
import json
import re
import shlex
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "curated-starter"
SPEC = importlib.util.spec_from_file_location("curated_example", EXAMPLE / "curate.py")
assert SPEC and SPEC.loader
curate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(curate)


class CuratedCollectionTests(unittest.TestCase):
    def setUp(self):
        self.original = (EXAMPLE / "items.json").read_bytes()
        self.sample = json.loads(self.original)
        self.today = date(2026, 10, 17)

    def cli(self, *args):
        return subprocess.run([sys.executable, str(EXAMPLE / "curate.py"), *args],
                              cwd=EXAMPLE, capture_output=True, text=True, encoding="utf-8",
                              check=False, timeout=10)

    def fixture(self, data):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "collection.json"
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return path

    def test_example_output_and_no_mutation(self):
        text = self.cli("--as-of", "2026-10-17")
        self.assertEqual(text.returncode, 0, text.stderr)
        self.assertEqual(text.stdout.count("**Use when:**"), 3)
        self.assertIn("## Community", text.stdout)
        self.assertNotIn("**Review due**", text.stdout)
        self.assertEqual((EXAMPLE / "items.json").read_bytes(), self.original)

    def test_json_report_is_deterministic(self):
        options = ("--as-of", "2026-10-17", "--format", "json")
        a, b = self.cli(*options), self.cli(*options)
        self.assertEqual(a.returncode, 0, a.stderr)
        self.assertEqual(a.stdout, b.stdout)
        data = json.loads(a.stdout)
        self.assertEqual(data["review_due"], 0)
        self.assertEqual(len(data["entries"]), 3)

    def test_saved_markdown_identifies_review_age_policy_and_count(self):
        # The sample was reviewed on 2026-10-17: exactly 180 days earlier.
        for max_age, due in ((180, 0), (179, 3), (181, 0)):
            with self.subTest(max_age=max_age):
                options = ("--as-of", "2027-04-15", "--max-age-days", str(max_age))
                advisory = self.cli(*options)
                strict = self.cli(*options, "--fail-on-stale")
                machine = self.cli(*options, "--format", "json")
                self.assertEqual(advisory.returncode, 0, advisory.stderr)
                self.assertEqual(strict.returncode, 2 if due else 0, strict.stderr)
                self.assertEqual(machine.returncode, 0, machine.stderr)
                self.assertEqual(advisory.stdout, strict.stdout)
                self.assertIn(
                    f"Review due when older than {max_age} days: {due} of 3 entries.",
                    advisory.stdout,
                )
                self.assertEqual(advisory.stdout.count("**Review due**"), due)
                data = json.loads(machine.stdout)
                self.assertEqual(data["max_age_days"], max_age)
                self.assertEqual(data["review_due"], due)

    def test_old_review_is_due_but_not_claimed_broken(self):
        result = self.cli("--as-of", "2027-05-01", "--fail-on-stale")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout.count("**Review due**"), 3)
        result = self.cli("--as-of", "2027-05-01")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_documented_cli_commands_and_exit_meanings(self):
        readme = (EXAMPLE / "README.md").read_text(encoding="utf-8")
        commands = [
            tuple(shlex.split(line))
            for line in re.findall(r"^python curate\.py (.+)$", readme, re.MULTILINE)
        ]
        # Deliberately allow only these fixture commands: no shell, custom
        # input paths, or other executables may be run from documentation.
        self.assertEqual(commands, [
            ("--as-of", "2026-10-17"),
            ("--as-of", "2026-10-17", "--format", "json"),
            ("--as-of", "2027-05-01", "--fail-on-stale"),
            ("--as-of", "2027-05-01"),
            ("--as-of", "2026-10-16"),
            ("--format", "invalid"),
        ])
        fresh, fresh_json, due, advisory, invalid_input, invalid_arg = [
            self.cli(*args) for args in commands
        ]
        for result, code in ((fresh, 0), (fresh_json, 0), (due, 2), (advisory, 0)):
            self.assertEqual(result.returncode, code, result.stderr)
            self.assertEqual(result.stderr, "")
            self.assertTrue(result.stdout)
        self.assertEqual(re.findall(r"^## (.+)$", fresh.stdout, re.MULTILINE),
                         ["Community", "Curation", "Maintenance"])
        self.assertNotIn("**Review due**", fresh.stdout)
        self.assertEqual(json.loads(fresh_json.stdout)["review_due"], 0)
        self.assertEqual(len(json.loads(fresh_json.stdout)["entries"]), 3)
        self.assertEqual(due.stdout, advisory.stdout)
        self.assertEqual(due.stdout.count("**Review due**"), 3)
        self.assertEqual(invalid_input.returncode, 1)
        self.assertEqual(invalid_input.stdout, "")
        self.assertEqual(invalid_input.stderr, "Invalid collection input or unavailable file\n")
        self.assertEqual(invalid_arg.returncode, 2)
        self.assertEqual(invalid_arg.stdout, "")
        self.assertIn("invalid choice", invalid_arg.stderr)
        self.assertEqual((EXAMPLE / "items.json").read_bytes(), self.original)

    def test_abbreviated_long_options_are_argument_errors(self):
        for args in (
            ("--forma", "json"),
            ("--fail-on-stal",),
            ("--max-age", "90"),
            ("--as-o", "2026-10-17"),
        ):
            with self.subTest(args=args):
                result = self.cli(*args)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertIn("unrecognized arguments", result.stderr)

    def test_explicit_custom_data_option_with_space_in_path(self):
        path = self.fixture(self.sample).with_name("custom collection.json")
        path.write_text(json.dumps(self.sample), encoding="utf-8")
        result = self.cli("--data=" + str(path), "--as-of", "2026-10-17",
                          "--format", "json", "--max-age-days", "90")
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output["max_age_days"], 90)
        self.assertEqual(len(output["entries"]), 3)
        self.assertEqual(output["review_due"], 0)

    def test_duplicate_url_or_id_is_rejected(self):
        item = self.sample["entries"][0].copy()
        self.sample["entries"].append(item)
        with self.assertRaisesRegex(ValueError, "duplicate item id"):
            curate.validate(self.sample, self.today)
        self.sample["entries"][-1]["id"] = "new-id"
        with self.assertRaisesRegex(ValueError, "Duplicate destination"):
            curate.validate(self.sample, self.today)

    def test_unsafe_urls_and_dates_are_rejected(self):
        for url in ("http://example.com", "https://example.com/hello)evil", "https://user@example.com/x",
                    "https://example.com/x y", "javascript:alert(1)", "https://example.com/#frag"):
            with self.subTest(url=url):
                changed = json.loads(json.dumps(self.sample))
                changed["entries"][0]["url"] = url
                with self.assertRaises(ValueError):
                    curate.validate(changed, self.today)
        for when in ("2026-02-30", "2026-1-1", "2027-01-01"):
            with self.subTest(when=when):
                changed = json.loads(json.dumps(self.sample))
                changed["entries"][0]["verified_on"] = when
                with self.assertRaises(ValueError):
                    curate.validate(changed, self.today)

    def test_missing_notes_and_shape_are_rejected(self):
        changed = json.loads(json.dumps(self.sample))
        del changed["entries"][0]["limitation"]
        with self.assertRaisesRegex(ValueError, "Invalid item fields"):
            curate.validate(changed, self.today)
        changed = json.loads(json.dumps(self.sample))
        changed["entries"][0]["why"] = ""
        with self.assertRaisesRegex(ValueError, "Invalid why"):
            curate.validate(changed, self.today)

    def test_safe_markdown_escapes_source_notes(self):
        changed = json.loads(json.dumps(self.sample))
        changed["entries"][0]["title"] = "Guide ](https://other.test) <script>"
        changed["entries"][0]["why"] = "This is useful because <script> is not markup."
        output = curate.markdown(curate.report(changed, self.today, 180))
        self.assertIn("&lt;script&gt;", output)
        self.assertNotIn("<script>", output)
        self.assertIn("Guide \\](https://other.test)", output)

    def test_markdown_preserves_literal_heading_and_link_destination(self):
        changed = json.loads(json.dumps(self.sample))
        changed["title"] = "Release notes ###"
        for url in (
            "https://example.com/a&copy;?a=1&b=2",
            "https://example.com/a?name=&amp;",
            "https://example.com/a?name=%26copy%3B",
        ):
            with self.subTest(url=url):
                changed["entries"][0]["url"] = url
                path = self.fixture(changed)
                output = self.cli("--data", str(path), "--as-of", "2026-10-17")
                self.assertEqual(0, output.returncode, output.stderr)
                self.assertTrue(output.stdout.startswith("# Release notes \\#\\#\\#\n"))
                self.assertIn("(" + url.replace("&", "&amp;") + ")**", output.stdout)
                machine = self.cli("--data", str(path), "--as-of", "2026-10-17",
                                   "--format", "json")
                self.assertEqual(0, machine.returncode, machine.stderr)
                entries = json.loads(machine.stdout)["entries"]
                entry = next(item for item in entries if item["id"] == changed["entries"][0]["id"])
                self.assertEqual(url, entry["url"])

    def test_duplicate_json_object_keys_are_rejected(self):
        # json.loads normally keeps only the last spelling of an object key.
        # A collection audit must not silently discard conflicting metadata.
        original = self.original.decode("utf-8")
        variations = (
            original.replace(
                '"title": "Repository stewardship references",',
                '"title": "Stale unreviewed title",\n  "title": "Repository stewardship references",',
                1,
            ),
            original.replace(
                '"id": "github-community-profile",',
                '"id": "discarded-id",\n      "id": "github-community-profile",',
                1,
            ),
        )
        for source in variations:
            with self.subTest(source=source[:60]):
                self.assertNotEqual(source, original)
                temp = tempfile.TemporaryDirectory()
                self.addCleanup(temp.cleanup)
                path = Path(temp.name) / "duplicate.json"
                path.write_text(source, encoding="utf-8")
                result = self.cli("--data", str(path), "--as-of", "2026-10-17")
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn("Invalid collection input", result.stderr)
                self.assertEqual(result.stdout, "")

    def test_bad_inputs_have_generic_cli_errors(self):
        changed = json.loads(json.dumps(self.sample))
        changed["entries"][0]["url"] = "https://example.com/]secret-title"
        path = self.fixture(changed)
        result = self.cli("--data", str(path), "--as-of", "2026-10-17")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Invalid collection input", result.stderr)
        self.assertNotIn("secret-title", result.stderr)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
