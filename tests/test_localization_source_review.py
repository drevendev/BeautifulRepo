"""Run the documented source-entry review recipe in disposable Git repositories."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

GUIDE = Path(__file__).resolve().parents[1] / "guides/readme-localization.md"
GIT = shutil.which("git")
SH = shutil.which("sh")
SOURCE = "synthetic original README\n"
CHANGED = "synthetic changed README\n"


@unittest.skipUnless(os.name == "posix" and GIT and SH, "requires POSIX shell and Git")
class LocalizationSourceReviewTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.repo = root / "repo"
        self.repo.mkdir()
        self.primary = self.repo / "README.md"
        self.script = root / "check-source.sh"
        blocks = re.findall(
            r"^```sh\n(#!/bin/sh\n# Usage: sh check-source\.sh "
            r"REVIEWED_COMMIT TARGET_COMMIT\n.*?)^```$",
            GUIDE.read_text(encoding="utf-8"), re.MULTILINE | re.DOTALL,
        )
        self.assertEqual(1, len(blocks))
        self.script.write_text(blocks[0], encoding="utf-8")
        # Avoid user config, signing, hooks and an inherited Git worktree/index.
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        self.git("init", "--quiet", "--template=")
        self.git("config", "user.name", "Synthetic maintainer")
        self.git("config", "user.email", "maintainer@example.invalid")
        self.git("config", "core.filemode", "true")
        self.empty = self.commit("Empty source")
        self.primary.write_text(SOURCE, encoding="utf-8")
        self.original = self.commit("Original source")

    def run_command(self, args, cwd=None):
        return subprocess.run(
            args, cwd=cwd or self.repo, env=self.env, capture_output=True,
            text=True, encoding="utf-8", timeout=30, check=False,
        )

    def git(self, *args):
        result = self.run_command([GIT, *args])
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        return result.stdout.strip()

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "--quiet", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD")

    def compare(self, before, after, code, message, cwd=None):
        result = self.run_command([SH, str(self.script), before, after], cwd)
        self.assertEqual(code, result.returncode, result.stdout + result.stderr)
        self.assertEqual(message, result.stdout.strip())
        for content in (SOURCE.strip(), CHANGED.strip()):
            self.assertNotIn(content, result.stdout + result.stderr)

    def test_committed_endpoints_not_worktree_or_intermediate_history(self):
        unchanged = "UNCHANGED: source entry"
        review = "REVIEW: source entry changed"
        self.compare(self.original, self.original, 0, unchanged)
        nested = self.repo / "docs"
        nested.mkdir()
        (nested / "note.md").write_text("unrelated\n", encoding="utf-8")
        unrelated = self.commit("Unrelated change")
        self.compare(self.original, unrelated, 0, unchanged, cwd=nested)
        self.primary.write_text(CHANGED, encoding="utf-8")
        self.git("add", "README.md")
        self.compare(self.original, unrelated, 0, unchanged)
        changed = self.commit("Changed source")
        self.compare(self.original, changed, 1, review)
        self.primary.write_text(SOURCE, encoding="utf-8")
        reverted = self.commit("Reverted source")
        self.compare(self.original, reverted, 0, unchanged)
        self.primary.chmod(0o755)
        executable = self.commit("Mode only")
        self.compare(self.original, executable, 1, review)

    def test_unavailable_source_entries_fail_closed(self):
        target = "UNKNOWN: target source"
        reviewed = "UNKNOWN: reviewed source"
        self.compare(self.empty, self.original, 2, reviewed)
        self.compare(self.empty, self.empty, 2, reviewed)
        self.compare(self.original, "not-a-real-revision", 2, target)
        self.primary.unlink()
        deleted = self.commit("Deleted source")
        self.compare(self.original, deleted, 2, target)
        self.primary.symlink_to("missing.md")
        symlink = self.commit("Symlink source")
        self.compare(self.original, symlink, 2, target)
        self.primary.unlink()
        self.primary.mkdir()
        (self.primary / "child.md").write_text("nested\n", encoding="utf-8")
        directory = self.commit("Directory source")
        self.compare(self.original, directory, 2, target)
        result = self.run_command([SH, str(self.script), self.original])
        self.assertEqual(2, result.returncode)
