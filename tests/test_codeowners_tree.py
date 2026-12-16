"""Exercise the committed-tree inventory in the CODEOWNERS guide."""
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("git"), "Git is required for the synthetic tree comparison")
class CodeownersTreeTests(unittest.TestCase):
    def test_base_and_head_inventories_are_distinct(self):
        guide = (ROOT / "guides/codeowners.md").read_text(encoding="utf-8")
        commands = re.findall(r"^git ls-tree --name-only (?:BASE_SHA|HEAD_SHA) -- .+$", guide, re.M)
        self.assertEqual(2, len(commands))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            def git(*args):
                result = subprocess.run(
                    ["git", *args], cwd=root, capture_output=True, text=True,
                    check=True, timeout=15,
                )
                return result.stdout.strip()

            git("init", "-q")
            git("config", "user.name", "Synthetic Example")
            git("config", "user.email", "example@example.invalid")
            git("config", "commit.gpgsign", "false")
            (root / "CODEOWNERS").write_text("* @example-base\n", encoding="utf-8")
            git("add", "CODEOWNERS")
            git("commit", "-qm", "base")
            base = git("rev-parse", "HEAD")
            (root / ".github").mkdir()
            (root / ".github" / "CODEOWNERS").write_text(
                "* @example-head\n", encoding="utf-8",
            )
            git("add", ".github/CODEOWNERS")
            git("commit", "-qm", "head")
            head = git("rev-parse", "HEAD")
            outputs = []
            for command, placeholder, revision in zip(
                commands, ("BASE_SHA", "HEAD_SHA"), (base, head), strict=True,
            ):
                args = shlex.split(command)
                self.assertEqual(placeholder, args[3])
                args[3] = revision
                outputs.append(set(git(*args[1:]).splitlines()))
            self.assertEqual({"CODEOWNERS"}, outputs[0])
            self.assertEqual({".github/CODEOWNERS", "CODEOWNERS"}, outputs[1])
            self.assertEqual("", git("status", "--porcelain"))
