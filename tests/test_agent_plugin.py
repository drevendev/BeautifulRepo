"""Contract for the Claude Code / Codex plugin: manifests agree and skills stay safe and portable."""
import json
import os
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
NAME = "beautifulrepo"
PORTABLE_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}  # allowed-tools is experimental, never a security boundary
SKILL_NAME = re.compile(r"[a-z0-9](?:[a-z0-9]|-(?!-)){0,63}\Z")


def load(relative: str) -> dict:
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Validate the scalar frontmatter subset used by our portable skills."""
    lines = text.splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        raise AssertionError("SKILL.md needs a closed YAML frontmatter block")
    end = lines.index("---", 1)
    fields: dict[str, str] = {}
    for line in lines[1:end]:
        key, separator, value = line.partition(": ")
        if not separator or not key or key in fields:
            raise AssertionError(f"malformed or duplicate frontmatter field: {line!r}")
        fields[key] = value
    return fields, "\n".join(lines[end + 1:])


class PluginManifestTests(unittest.TestCase):
    def test_names_and_versions_agree_across_both_agents(self):
        claude, portable = load(".claude-plugin/plugin.json"), load("plugin.json")
        claude_market, codex_market = load(".claude-plugin/marketplace.json"), load(".agents/plugins/marketplace.json")
        self.assertEqual(claude["name"], NAME)
        self.assertEqual(portable["name"], NAME)
        self.assertEqual(claude["version"], portable["version"])
        for market in (claude_market, codex_market):
            with self.subTest(market=market["name"]):
                self.assertEqual(market["name"], NAME)
                self.assertEqual([plugin["name"] for plugin in market["plugins"]], [NAME])
                self.assertNotIn("version", market["plugins"][0])
        self.assertEqual(claude_market["plugins"][0]["source"], "./")
        self.assertEqual(codex_market["plugins"][0]["source"], {"source": "local", "path": "./"})

    def test_descriptions_cover_the_four_candidate_skills(self):
        claude = load(".claude-plugin/plugin.json")
        portable = load("plugin.json")
        marketplace = load(".claude-plugin/marketplace.json")["plugins"][0]
        self.assertEqual(claude["description"], portable["description"])
        descriptions = {
            "shared manifest": portable["description"],
            "Codex short": portable["extensions"]["com.openai"]["interface"]["shortDescription"],
            "Codex long": portable["extensions"]["com.openai"]["interface"]["longDescription"],
            "Claude marketplace": marketplace["description"],
        }
        for label, description in descriptions.items():
            with self.subTest(description=label):
                for capability in ("audit", "readme", "trust", "release"):
                    self.assertIn(capability, description.lower())

    def test_development_install_examples_share_one_immutable_candidate(self):
        """One pinned source must govern both host instructions and evaluation fixtures."""
        guide = (ROOT / "guides/agent-plugin.md").read_text(encoding="utf-8")
        checkout_pattern = (
            r"(?m)^[ \t]*git -C BeautifulRepo-candidate checkout --detach "
            r"([a-f0-9]{40})[ \t]+&&[ \t]*$"
        )
        checkouts = re.findall(checkout_pattern, guide)
        self.assertEqual(len(checkouts), 1, "need one active full-SHA checkout")
        candidate = checkouts[0]
        self.assertEqual(candidate, "600a02c1aff45580ba517c2af2fa8fe4ea8b4f7c")
        self.assertIn("git -C BeautifulRepo-candidate rev-parse HEAD", guide)
        self.assertIn("claude plugin marketplace add ./BeautifulRepo-candidate", guide)
        self.assertIn("codex plugin marketplace add ./BeautifulRepo-candidate", guide)
        self.assertIn("claude plugin install beautifulrepo@beautifulrepo", guide)
        preflight = "claude plugin validate ./BeautifulRepo-candidate"
        self.assertIn(preflight, guide)
        self.assertLess(
            guide.index(preflight),
            guide.index("claude plugin marketplace add ./BeautifulRepo-candidate"),
        )
        self.assertNotRegex(
            guide,
            r"(?m)^claude plugin marketplace add drevendev/BeautifulRepo@[a-f0-9]{40}$",
        )
        self.assertIn(
            f"https://github.com/drevendev/BeautifulRepo/tree/{candidate}",
            guide,
        )

        roadmap = (ROOT / "ROADMAP.md").read_text(encoding="utf-8")
        roadmap_pins = re.findall(r"is pinned to `([a-f0-9]{40})`", roadmap)
        self.assertEqual(roadmap_pins, [candidate])
        comparison = (ROOT / "evals/three-arm-comparison.md").read_text(
            encoding="utf-8"
        )
        self.assertIn(
            f"https://github.com/drevendev/BeautifulRepo/tree/{candidate}",
            comparison,
        )
        matrix = (ROOT / "evals/manual-smoke.md").read_text(encoding="utf-8")
        self.assertIn(
            f"https://github.com/drevendev/BeautifulRepo/tree/{candidate}",
            matrix,
        )
        self.assertEqual(re.findall(checkout_pattern, matrix), [candidate])
        self.assertIn(
            f"--expected-commit {candidate}",
            guide,
            "cache comparison must verify the same source as the host trial",
        )
        self.assertIn(
            f"https://github.com/drevendev/BeautifulRepo/tree/{candidate}/evals",
            guide,
            "fixture files must be taken from the tested source revision",
        )

        # Keep the earlier pin reproducible without mixing its evaluation
        # fixtures, cache hashes, or installation instructions with the new pin.
        historical = "8947574399df2cc11e8ded41cecbef70be4808c6"
        self.assertNotEqual(candidate, historical)
        self.assertIn("Historical source pin", guide)
        self.assertIn(historical, guide)
        self.assertIn(historical, comparison)
        self.assertIn("**historical**", comparison)
        self.assertIn("earlier", guide)
        self.assertIn("embedded at this source commit", guide)

    def test_current_candidate_bundles_cache_verifier_and_keeps_historical_pins(self):
        """The current source includes the hard-link guard; old pins remain historical."""
        guide = (ROOT / "guides/agent-plugin.md").read_text(encoding="utf-8")
        matrix = (ROOT / "evals/manual-smoke.md").read_text(encoding="utf-8")
        candidate = "600a02c1aff45580ba517c2af2fa8fe4ea8b4f7c"
        historical = "70b792b7f09d4bd03e36b6ca1cf6c869e5036872"
        section = guide.split("## Verify cached skill definitions", 1)[1].split(
            "## Standalone skill-manager installations", 1
        )[0]
        self.assertIn(
            "BeautifulRepo-candidate/scripts/plugin_install_verify.py", guide
        )
        self.assertNotIn(
            "BeautifulRepo-verifier/scripts/plugin_install_verify.py", guide
        )
        self.assertIn(f"--expected-commit {candidate}", guide)
        self.assertIn("--source /absolute/path/to/BeautifulRepo-candidate", guide)
        self.assertIn("--installed /absolute/path/to/actual-installed-plugin-cache", guide)
        self.assertIn("hard-linked installed files", section)
        self.assertIn("different\nphysical roots", section)
        self.assertIn(f"HEAD == {candidate}", section)
        self.assertIn("INCOMPLETE (exit 2)", section)
        self.assertIn("MISMATCH (exit 1)", section)
        self.assertIn("exit 0", section)
        self.assertIn("optional manifests", section)
        self.assertIn(historical, section)
        self.assertIn("a9e0cd185c4bad8c9a7bd3679d4cb00391e6a0dc", section)
        self.assertIn("56d1c0236000354647cd1ea1987354a3c0025e70", section)
        self.assertIn("8947574…", section)
        self.assertIn("embedded in this **current** source", matrix)
        self.assertIn("host skill discovery", section)

    def test_manifest_versions_are_valid(self):
        for path in (".claude-plugin/plugin.json", "plugin.json"):
            version = load(path)["version"]
            with self.subTest(manifest=path):
                self.assertRegex(version, r"\A\d+\.\d+\.\d+(?:-dev\.\d+)?\Z")

    def test_tagged_release_matches_manifests_and_dated_changelog(self):
        ref = os.environ.get("GITHUB_REF", "")
        if not ref.startswith("refs/tags/v"):
            self.skipTest("not running on a v* tag")
        version = ref.removeprefix("refs/tags/v")
        self.assertRegex(version, r"\A\d+\.\d+\.\d+\Z")
        for path in (".claude-plugin/plugin.json", "plugin.json"):
            self.assertEqual(load(path)["version"], version, path)
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        heading = rf"(?m)^## \[v{re.escape(version)}\]\s+[—–-]\s+\d{{4}}-\d{{2}}-\d{{2}}\s*$"
        self.assertRegex(changelog, heading)

    def test_local_tool_skills_require_a_desktop_executor(self):
        """Public skills run local Python/Git; web-only execution cannot audit a checkout."""
        manifest = load("plugin.json")
        self.assertIs(manifest["extensions"]["com.openai"].get("requires_local_executor"), True)

    def test_codex_reads_only_the_portable_manifest(self):
        # A .codex-plugin/plugin.json overrides the portable one and has broken `codex plugin add`.
        self.assertFalse((ROOT / ".codex-plugin/plugin.json").exists())

    def test_install_guide_is_reachable(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("(guides/agent-plugin.md)", readme)
        guide = (ROOT / "guides/agent-plugin.md").read_text(encoding="utf-8")
        self.assertIn("claude plugin install beautifulrepo@beautifulrepo", guide)
        self.assertIn(
            "codex plugin marketplace add drevendev/BeautifulRepo --ref v0.2.0",
            guide,
        )
        self.assertIn("codex plugin marketplace list", guide)
        self.assertIn("Plugins Directory", guide)
        self.assertIn("FAIL/INCONCLUSIVE", guide)

    def test_codex_guide_distinguishes_marketplace_from_plugin_install(self):
        guide = (ROOT / "guides/agent-plugin.md").read_text(encoding="utf-8")
        released = guide.split(
            "## Install the released audit skill (v0.2.0)", 1
        )[1].split("## Try all four skills", 1)[0]
        candidate = guide.split(
            "## Try all four skills from a pinned development candidate", 1
        )[1].split("## Verify cached skill definitions", 1)[0]

        # Marketplace registration is not installation in either route.
        self.assertRegex(
            released,
            r"(?s)`codex plugin marketplace add`.{0,90}registers a source;"
            r" it does\s+not install the plugin",
        )
        self.assertIn("Registration alone is **not** installation", candidate)
        for name, section in (("release", released), ("candidate", candidate)):
            with self.subTest(path=name):
                self.assertIn(
                    "https://developers.openai.com/learn/developers-codex-plugin",
                    section,
                )
                self.assertIn("https://developers.openai.com/plugins/build/plugins", section)
                self.assertIn("`/plugins`", section)
                self.assertIn("**Install plugin**", section)
                self.assertIn("Plugins Directory", section)
                self.assertRegex(section, r"(?s)installed.*cache")

        for unsupported_command in ("add", "remove", "update"):
            with self.subTest(command=unsupported_command):
                self.assertNotRegex(
                    guide,
                    rf"(?m)^\s*codex plugin {unsupported_command}\s",
                    "Do not advertise an unverified Codex plugin-management command",
                )


class FrontmatterParserTests(unittest.TestCase):
    def test_duplicate_and_unclosed_frontmatter_fail(self):
        for sample in (
            "---\nname: audit-repo\nname: other\n---\n",
            "---\nname: audit-repo\n",
            "---\ninvalid line\n---\n",
        ):
            with self.subTest(sample=sample):
                with self.assertRaises(AssertionError):
                    frontmatter(sample)


class SkillTests(unittest.TestCase):
    def skills(self):
        found = sorted((ROOT / "skills").glob("*/SKILL.md"))
        self.assertTrue(found, "no skills found")
        return found

    def test_frontmatter_is_portable_and_triggers_are_explicit(self):
        for path in self.skills():
            fields, body = frontmatter(path.read_text(encoding="utf-8"))
            with self.subTest(skill=path.parent.name):
                self.assertLessEqual(set(fields), PORTABLE_KEYS)
                self.assertEqual(fields["name"], path.parent.name)
                self.assertRegex(fields["name"], SKILL_NAME)
                self.assertTrue(fields["description"].strip())
                self.assertLessEqual(len(fields["description"]), 1024)
                if "compatibility" in fields:
                    self.assertLessEqual(len(fields["compatibility"]), 500)
                self.assertIn("Use when", fields["description"])
                self.assertIn("Do not use", fields["description"])
                self.assertLess(len(body.splitlines()), 500)

    def test_skill_root_discovery_is_relative_to_the_skill_directory(self):
        """Portable fallback must walk from skills/<name>/, not the SKILL.md file."""
        for path in self.skills():
            with self.subTest(skill=path.parent.name):
                self.assertEqual((path.parent / ".." / "..").resolve(), ROOT.resolve())
                body = path.read_text(encoding="utf-8")
                self.assertIn("directory containing", body)
                self.assertIn("`../..`", body)

    def test_skills_reference_files_that_exist(self):
        for path in self.skills():
            text = path.read_text(encoding="utf-8")
            with self.subTest(skill=path.parent.name):
                self.assertIn("guides/agent-safety.md", text)
                for relative in set(re.findall(r"\b((?:tools|checklists|guides|templates)/[\w./-]+\.(?:py|md))", text)):
                    target = (ROOT / relative).resolve()
                    self.assertTrue(target.is_relative_to(ROOT.resolve()), relative)
                    self.assertTrue(target.is_file(), relative)

    def test_all_skill_version_probes_are_isolated_before_checker_execution(self):
        for path in self.skills():
            body = path.read_text(encoding="utf-8")
            with self.subTest(skill=path.parent.name):
                probe = '<py> -I -S -c "import sys; sys.exit(sys.version_info < (3, 11))"'
                self.assertIn(probe, body)
                self.assertNotIn('<py> -c "import sys;', body)
                self.assertIn("trusted working directory outside", body)
                self.assertIn("virtual environment supplied by the", body)
                first_check = re.search(r'-I "R/(?:tools|scripts)/\w+\.py"', body)
                self.assertIsNotNone(first_check)
                self.assertLess(body.index(probe), first_check.start())

    def test_audit_using_skills_select_audience_profile(self):
        """Keep the CLI's audience choice explicit in each audit-using skill."""
        for name in ("audit-repo", "improve-readme", "trust-surfaces"):
            body = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            with self.subTest(skill=name):
                self.assertIn("--profile private", body)
                self.assertIn("--profile internal", body)
                self.assertIn("default public guidance", body)
                self.assertIn("do not infer actual GitHub visibility", body)
                self.assertIn("Report the selected profile", body)
                if name != "audit-repo":
                    self.assertIn("same profile when re-running the audit", body)

    def test_audit_using_skills_identify_selected_documents(self):
        for name in ("audit-repo", "improve-readme", "trust-surfaces"):
            body = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            with self.subTest(skill=name):
                self.assertIn(
                    '<py> -I "R/tools/repo_audit.py" "T" --format json --fail-on never --document-candidates',
                    body,
                )
                self.assertIn("document_candidates", body)
                self.assertIn("read_files", body)
        readme = (ROOT / "skills" / "improve-readme" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("selected path is not `README.md`, do not use either helper", readme)
        self.assertIn("Never silently substitute a lower-priority root README", readme)
        self.assertIn("request fresh approval", readme)
        pre_write = " ".join(readme.split("## 4. After a later explicit approval", 1)[1].split("## 5.", 1)[0].split())
        for phrase in (
            "Re-run the read-only entry-point inventory before any write, "
            "using the same profile as before.",
            "Stop without edits if the audit fails",
            "inventory is missing or invalid",
            "selected README is absent from `read_files`",
            "even if the path and candidate list are unchanged",
            "`--fail-on never` alone does not establish a successful read",
        ):
            with self.subTest(pre_write_contract=phrase):
                self.assertIn(phrase, pre_write)

    def test_release_skill_explains_both_root_inventory_boundaries(self):
        """Static consumer contract, not an installed-model evaluation."""
        body = (ROOT / "skills" / "draft-release-notes" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        history = body.split("## 3. Collect exact local history", 1)[1].split(
            "## 4. Inspect evidence", 1
        )[0]
        self.assertIn('<py> -I "R/scripts/release_inventory.py" "T" --include-root', history)
        normalized = " ".join(history.split())
        for phrase in (
            "do not combine it with `--base`",
            "**Unreleased draft**",
            "full `base_commit` and `head_commit` hashes",
            "When `includes_root: true` is present, the root commit is included",
            "When the marker is absent, the root commit is excluded",
            "Neither mode proves that no release has ever been published",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, normalized)

    def test_tool_commands_are_isolated_explicit_and_read_only(self):
        for path in self.skills():
            commands = [line for line in path.read_text(encoding="utf-8").splitlines()
                        if re.search(r'-I "R/(?:tools|scripts)/\w+\.py"', line)]
            with self.subTest(skill=path.parent.name):
                self.assertTrue(commands, "skill runs no BeautifulRepo tool")
                for line in commands:
                    self.assertNotIn("--write", line)
                    self.assertNotIn("catalog.py", line)
                    if "docs_links.py" in line or "html_navigation.py" in line:
                        self.assertIn('--root "T"', line)
                    if "repo_audit.py" in line or "release_inventory.py" in line:
                        self.assertIn('"T"', line)


if __name__ == "__main__":
    unittest.main()
