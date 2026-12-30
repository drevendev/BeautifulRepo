"""Keep the experimental MCP host-trial checkout examples pinned together.

This checks a documentation contract only. It does not install a model host,
run an MCP client or certify SDK/host compatibility.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest


GUIDE = Path(__file__).resolve().parents[1] / "guides" / "local-mcp.md"


class McpHostGuidePinTests(unittest.TestCase):
    def test_posix_windows_and_commit_link_use_one_immutable_revision(self):
        text = GUIDE.read_text(encoding="utf-8")
        match = re.search(
            r"\[BeautifulRepo `([0-9a-f]{40})`\]"
            r"\(https://github\.com/drevendev/BeautifulRepo/commit/\1\)",
            text,
        )
        self.assertIsNotNone(match, "guide must link the full pinned commit")
        pin = match.group(1)

        # Inspect copyable install commands, not unrelated explanatory prose.
        # Additional mentions of the pin must not break this contract test.
        posix = re.search(
            r"### Reproduce an immutable development checkout \(POSIX\)"
            r".*?```sh\n(.*?)\n```",
            text, re.S,
        )
        windows = re.search(
            r"### Windows PowerShell: immutable source and SDK preflight"
            r".*?```powershell\n(.*?)\n```",
            text, re.S,
        )
        self.assertIsNotNone(posix, "POSIX installation block is missing")
        self.assertIsNotNone(windows, "PowerShell installation block is missing")
        posix_commands = posix.group(1)
        windows_commands = windows.group(1)
        self.assertIn(f"git checkout --detach {pin}", posix_commands)
        self.assertIn(
            f'test "$(git rev-parse HEAD)" = "{pin}" || exit 1',
            posix_commands,
        )
        self.assertIn(f"$pin = '{pin}'", windows_commands)
        self.assertIn("git checkout --detach $pin", windows_commands)
        self.assertIn("$actual -ne $pin", windows_commands)
        # Enforce the same exact immutable SHA in every command occurrence.
        full_sha = r"(?<![0-9a-f])[0-9a-f]{40}(?![0-9a-f])"
        self.assertEqual(re.findall(full_sha, posix_commands), [pin, pin])
        self.assertEqual(re.findall(full_sha, windows_commands), [pin])

    def test_claude_local_registration_starts_in_the_target_directory(self):
        source = GUIDE.read_text(encoding="utf-8")
        section = source.split("### Claude Code: local-scope stdio entry", 1)[1]
        section = section.split("### Codex CLI:", 1)[0]
        posix = section.split("```sh\n", 1)[1].split("\n```", 1)[0]
        windows = section.split("```powershell\n", 1)[1].split("\n```", 1)[0]
        self.assertTrue(posix.startswith('cd "$BR_ROOT" || exit 1\n'))
        self.assertIn('--root "$BR_ROOT" || exit 1', posix)
        self.assertIn("claude mcp list || exit 1", posix)
        self.assertIn("claude mcp get beautifulrepo-audit || exit 1", posix)
        self.assertLess(
            windows.index("Set-Location -LiteralPath $brRoot -ErrorAction Stop"),
            windows.index("claude mcp add --scope local"),
        )
        self.assertEqual(windows.count("if ($LASTEXITCODE -ne 0)"), 4)
        self.assertIn("--root $brRoot", windows)
        self.assertIn("from that same\ndirectory", section)
        self.assertIn("from the same\nproject directory", section)
        self.assertIn("claude mcp remove beautifulrepo-audit --scope local", section)

    def test_claude_trial_requires_manual_scope_and_connection_checks(self):
        source = GUIDE.read_text(encoding="utf-8")
        section = source.split("### Claude Code: local-scope stdio entry", 1)[1]
        section = section.split("### Codex CLI:", 1)[0]
        preflight = section.split("```sh", 1)[0]
        self.assertIn("already exists in any scope", preflight)
        self.assertIn("may attempt connections", preflight)
        self.assertIn("not an atomic name reservation", preflight)
        self.assertIn("not proof that all scopes are clear", preflight)
        self.assertIn("even if the CLI exits zero", section)
        self.assertIn("Remove only an entry you verified was created by this trial", section)
        self.assertIn("inspect its scope rather than deleting it", section)

    @unittest.skipUnless(shutil.which("sh"), "POSIX shell unavailable")
    def test_claude_posix_registration_stops_on_each_cli_failure(self):
        source = GUIDE.read_text(encoding="utf-8")
        section = source.split("### Claude Code: local-scope stdio entry", 1)[1]
        block = section.split("```sh\n", 1)[1].split("\n```", 1)[0]
        stub = r"""
BR_PYTHON='/trial path/python'
BR_SERVER='/trial path/server.py'
BR_ROOT='/trial path/target'
cd() {
    [ "$#" -eq 1 ] && [ "$1" = "$BR_ROOT" ] && [ "$FAIL_AT" -ne 0 ]
}
count=0
claude() {
    count=$((count + 1))
    printf '%s\n' "$count"
    if [ "$count" -eq 2 ]; then
        [ "$#" -eq 14 ] && [ "$3" = "--scope" ] && [ "$4" = "local" ] && [ "$5" = "--transport" ] && [ "$6" = "stdio" ] && [ "$7" = "beautifulrepo-audit" ] && [ "$8" = "--" ] && [ "$9" = "$BR_PYTHON" ] && [ "${10}" = "-I" ] && [ "${11}" = "-B" ] && [ "${12}" = "$BR_SERVER" ] && [ "${13}" = "--root" ] && [ "${14}" = "$BR_ROOT" ] || return 99
    fi
    [ "$count" -ne "$FAIL_AT" ]
}
"""
        for fail_at in range(6):
            with self.subTest(fail_at=fail_at):
                result = subprocess.run(
                    ["sh", "-c", f"FAIL_AT={fail_at}\n" + stub + block],
                    capture_output=True, text=True, check=False, timeout=10,
                )
                expected = min(fail_at, 4)
                self.assertEqual(result.stdout.splitlines(), [str(i) for i in range(1, expected + 1)])
                self.assertEqual(result.returncode, int(fail_at < 5), result.stderr)

    def test_codex_registration_stops_on_each_command_failure(self):
        source = GUIDE.read_text(encoding="utf-8")
        section = source.split("### Codex CLI: stdio entry", 1)[1]
        section = section.split("### Report a real host result", 1)[0]
        posix = section.split("```" + "sh\n", 1)[1].split("\n" + "```", 1)[0]
        windows = section.split("```" + "powershell\n", 1)[1].split("\n" + "```", 1)[0]
        self.assertIn("already exists; do not replace another trial", section)
        self.assertIn("Only after every command in the chosen block succeeds", section)
        self.assertIn("Get-Command codex -ErrorAction Stop", windows)
        native_lines = [line.strip() for line in windows.splitlines()]
        commands = [i for i, line in enumerate(native_lines) if line.startswith("codex ")]
        self.assertEqual(len(commands), 4)
        for i in commands:
            self.assertTrue(native_lines[i + 1].startswith("if ($LASTEXITCODE -ne 0)"))
        self.assertIn("--root $brRoot", windows)
        self.assertEqual(posix.count("|| exit 1"), 4)

    @unittest.skipUnless(shutil.which("sh"), "POSIX shell unavailable")
    def test_codex_posix_registration_executes_no_later_command_after_failure(self):
        source = GUIDE.read_text(encoding="utf-8")
        section = source.split("### Codex CLI: stdio entry", 1)[1]
        block = section.split("```" + "sh\n", 1)[1].split("\n" + "```", 1)[0]
        stub = r"""
BR_PYTHON='/trial path/python'
BR_SERVER='/trial path/server.py'
BR_ROOT='/trial path/target'
count=0
codex() {
    count=$((count + 1))
    printf '%s\n' "$count"
    if [ "$count" -eq 2 ]; then
        [ "$#" -eq 10 ] && [ "$5" = "$BR_PYTHON" ] && [ "$8" = "$BR_SERVER" ] && [ "$9" = "--root" ] && [ "${10}" = "$BR_ROOT" ] || return 99
    fi
    [ "$count" -ne "$FAIL_AT" ]
}
"""
        for fail_at in range(5):
            with self.subTest(fail_at=fail_at):
                result = subprocess.run(
                    ["sh", "-c", f"FAIL_AT={fail_at}\n" + stub + block],
                    capture_output=True, text=True, check=False, timeout=10,
                )
                expected = fail_at or 4
                self.assertEqual(result.stdout.splitlines(), [str(i) for i in range(1, expected + 1)])
                self.assertEqual(result.returncode, int(bool(fail_at)), result.stderr)

    def test_host_trial_record_covers_both_fixtures_and_all_tools(self):
        source = GUIDE.read_text(encoding="utf-8")
        self.assertIn("../templates/MCP_HOST_TRIAL.template.md", source)
        record = (GUIDE.parent.parent / "templates" / "MCP_HOST_TRIAL.template.md").read_text(
            encoding="utf-8"
        )
        rows = re.findall(r"^\| (Healthy|Broken) \| ([a-z_]+) \|", record, re.M)
        expected = [(fixture, tool) for fixture in ("Healthy", "Broken") for tool in (
            "audit_repository", "check_documentation_links", "check_html_navigation",
        )]
        self.assertEqual(rows, expected)
        self.assertIn("| Evidence | Healthy root | Broken root |", record)
        for field in (
            "Configured absolute fixture root",
            "Initial successful snapshot reference",
            "Pre-existing registration name/scope check",
            "Registration command result and observed configured root",
            "Actual discovered tool names (not a config listing)",
            "Host closed and server child stopped",
            "Trial registration removed and absence confirmed",
            "Final successful snapshot reference and comparison",
        ):
            with self.subTest(field=field):
                self.assertIn(f"| {field} | | |", record)
        self.assertIn("observed setup and discovery for both distinct roots", record)
        self.assertIn("Verdict for this specific host/source/platform: NOT RUN", record)
        self.assertIn("not a\ncompleted tool check", source)

    def test_documented_fixture_preparation_copies_before_breaking(self):
        section = GUIDE.read_text(encoding="utf-8").split(
            "### Prepare two separate synthetic roots for the host trial", 1
        )[1]
        block = section.split("```python\n", 1)[1].split("\n```", 1)[0]
        fixtures = GUIDE.parent.parent / "tests" / "fixtures" / "agent-repos"

        def snapshot(root):
            return {p.relative_to(root).as_posix(): p.read_bytes()
                    for p in root.rglob("*") if p.is_file()}

        with tempfile.TemporaryDirectory() as temp:
            parent = Path(temp)
            checkout = parent / "BeautifulRepo"
            source = checkout / "tests" / "fixtures" / "agent-repos"
            source.mkdir(parents=True)
            for name in ("healthy", "broken-links"):
                shutil.copytree(fixtures / name, source / name)
            before = snapshot(source)
            script = parent / "prepare_trial.py"
            script.write_text(block, encoding="utf-8")
            command = [sys.executable, "-I", "-B", str(script)]
            result = subprocess.run(command, cwd=checkout, capture_output=True,
                                    text=True, timeout=15, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            trial = parent / "beautifulrepo-mcp-fixtures"
            self.assertEqual(result.stdout.splitlines(), [
                str((trial / name).resolve()) for name in ("healthy", "broken-links")
            ])
            expected = before.copy()
            del expected["broken-links/docs/missing.md"]
            self.assertEqual(snapshot(trial), expected)
            self.assertEqual(snapshot(source), before)
            repeat = subprocess.run(command, cwd=checkout, capture_output=True,
                                    text=True, timeout=15, check=False)
            self.assertNotEqual(repeat.returncode, 0)
            self.assertEqual(snapshot(trial), expected)
            self.assertEqual(snapshot(source), before)

    def test_documented_fixture_snapshot_compares_inventory_and_bytes(self):
        section = GUIDE.read_text(encoding="utf-8").split(
            "#### Capture a repeatable fixture snapshot", 1
        )[1]
        fence = chr(96) * 3
        block = section.split(fence + "python\n", 1)[1].split("\n" + fence, 1)[0]
        with tempfile.TemporaryDirectory() as temp:
            parent = Path(temp).resolve()
            root = parent / "fixture"
            root.mkdir()
            (root / "empty").mkdir()
            (root / "docs").mkdir()
            target = root / "docs" / "note.md"
            target.write_bytes(b"hello\n")
            script = parent / "snapshot_trial.py"
            script.write_text(block, encoding="utf-8")

            def run(output):
                return subprocess.run(
                    [sys.executable, "-I", "-B", str(script), str(root), str(output)],
                    capture_output=True, text=True, timeout=15, check=False,
                )

            before = parent / "before.json"
            first = run(before)
            self.assertEqual(first.returncode, 0, first.stderr)
            expected = {
                "docs": {"kind": "directory"},
                "docs/note.md": {
                    "kind": "file",
                    "sha256": hashlib.sha256(b"hello\n").hexdigest(),
                },
                "empty": {"kind": "directory"},
            }
            self.assertEqual(json.loads(before.read_bytes()), expected)
            again = parent / "again.json"
            self.assertEqual(run(again).returncode, 0)
            self.assertEqual(again.read_bytes(), before.read_bytes())

            previous = before.read_bytes()
            self.assertNotEqual(run(before).returncode, 0)
            self.assertEqual(before.read_bytes(), previous)
            inside = root / "snapshot.json"
            self.assertNotEqual(run(inside).returncode, 0)
            self.assertFalse(inside.exists())

            target.write_bytes(b"jello\n")
            after = parent / "after.json"
            self.assertEqual(run(after).returncode, 0)
            self.assertNotEqual(after.read_bytes(), previous)
            self.assertEqual(target.read_bytes(), b"jello\n")
            target.unlink()
            removed = parent / "removed.json"
            self.assertEqual(run(removed).returncode, 0)
            self.assertNotIn("docs/note.md", json.loads(removed.read_bytes()))

    def test_documented_fixture_snapshot_refuses_directory_alias(self):
        section = GUIDE.read_text(encoding="utf-8").split(
            "#### Capture a repeatable fixture snapshot", 1
        )[1]
        fence = chr(96) * 3
        block = section.split(fence + "python\n", 1)[1].split("\n" + fence, 1)[0]
        with tempfile.TemporaryDirectory() as temp:
            parent = Path(temp).resolve()
            root = parent / "fixture"
            root.mkdir()
            outside = parent / "outside"
            outside.mkdir()
            try:
                (root / "alias").symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("directory symlinks unavailable")
            script = parent / "snapshot_trial.py"
            script.write_text(block, encoding="utf-8")
            output = parent / "snapshot.json"
            result = subprocess.run(
                [sys.executable, "-I", "-B", str(script), str(root), str(output)],
                capture_output=True, text=True, timeout=15, check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(output.exists())

    def test_host_outcomes_remain_explicitly_unverified(self):
        text = GUIDE.read_text(encoding="utf-8")
        self.assertIn("has not passed a fresh\nClaude Code/Codex host installation", text)
        self.assertIn("not a released MCP version", text)
        self.assertIn("SDK smoke", text)


if __name__ == "__main__":
    unittest.main()
