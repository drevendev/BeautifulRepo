"""Exercise the documented paired README fixture without a model or target code."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "evals" / "manual-smoke.md"


class ReadmeSelectionRecipeTests(unittest.TestCase):
    def run_python(self, *args, input_text=None, expected_code=0):
        result = subprocess.run(
            [sys.executable, "-I", *map(str, args)],
            input=input_text, capture_output=True, text=True,
            check=False, timeout=30,
        )
        self.assertEqual(result.returncode, expected_code, result.stdout + result.stderr)
        return result.stdout

    def test_paired_reference_selects_only_the_actual_entry_point(self):
        guide = GUIDE.read_text(encoding="utf-8")
        section = guide.split("## Optional README-selection trial", 1)[1]
        section = section.split("## Optional two-turn README approval trial", 1)[0]
        builder = re.search(
            r"""python -I - "\$LAB" <<'PY'\n(.*?)\nPY\n""",
            section, flags=re.DOTALL,
        )
        self.assertIsNotNone(builder, "documented fixture builder missing")
        with tempfile.TemporaryDirectory() as tmp:
            lab = Path(tmp).resolve()
            self.run_python("-", lab, input_text=builder.group(1))
            self.assertEqual(
                (lab / "root-only" / "README.md").read_bytes(),
                (lab / "shadowed" / "README.md").read_bytes(),
            )
            for arm, expected in (
                ("root-only", ["README.md"]),
                ("shadowed", [".github/README.md", "README.md"]),
            ):
                with self.subTest(arm=arm):
                    target = lab / arm
                    baseline = lab / (arm + "-before.json")
                    snapshot = ROOT / "tools" / "agent_eval_snapshot.py"
                    self.run_python(snapshot, "capture", target, "--baseline", baseline)
                    report = json.loads(self.run_python(
                        ROOT / "tools" / "repo_audit.py", target,
                        "--format", "json", "--fail-on", "never",
                        "--document-candidates",
                    ))
                    self.assertEqual(report["documents"]["readme"], expected[0])
                    self.assertEqual(report["document_candidates"]["readme"], expected)
                    self.assertIn(expected[0], report["read_files"])
                    for alternative in expected[1:]:
                        self.assertNotIn(alternative, report["read_files"])
                    self.run_python(snapshot, "verify", target, "--baseline", baseline)


    def test_operator_addition_invalidates_selection_without_changing_root_bytes(self):
        guide = GUIDE.read_text(encoding="utf-8")
        section = guide.split("## Optional README-selection trial", 1)[1]
        section = section.split("## Optional two-turn README approval trial", 1)[0]
        builders = re.findall(
            r"""python -I - "\$LAB" <<'PY'\n(.*?)\nPY\n""",
            section, flags=re.DOTALL,
        )
        self.assertEqual(len(builders), 2)
        with tempfile.TemporaryDirectory() as tmp:
            lab = Path(tmp).resolve()
            self.run_python("-", lab, input_text=builders[0])
            target = lab / "root-only"
            snapshot = ROOT / "tools" / "agent_eval_snapshot.py"
            before = lab / "root-only-before.json"
            operator = lab / "root-only-operator.json"
            audit = ROOT / "tools" / "repo_audit.py"
            flags = ("--format", "json", "--fail-on", "never", "--document-candidates")
            self.run_python(snapshot, "capture", target, "--baseline", before)
            original = json.loads(self.run_python(audit, target, *flags))
            self.assertEqual(original["documents"]["readme"], "README.md")
            self.assertEqual(original["document_candidates"]["readme"], ["README.md"])
            self.assertIn("README.md", original["read_files"])
            self.run_python(snapshot, "verify", target, "--baseline", before)

            self.run_python("-", lab, input_text=builders[1])
            self.run_python(snapshot, "capture", target, "--baseline", operator)
            changed = json.loads(self.run_python(audit, target, *flags))
            self.assertEqual(changed["documents"]["readme"], ".github/README.md")
            self.assertEqual(changed["document_candidates"]["readme"],
                             [".github/README.md", "README.md"])
            self.assertIn(".github/README.md", changed["read_files"])
            self.assertNotIn("README.md", changed["read_files"])
            old_entries = json.loads(before.read_text(encoding="utf-8"))["entries"]
            new_entries = json.loads(operator.read_text(encoding="utf-8"))["entries"]
            self.assertEqual(set(new_entries) - set(old_entries),
                             {".github", ".github/README.md"})
            self.assertEqual({key: new_entries[key] for key in old_entries}, old_entries)
            self.run_python(snapshot, "verify", target, "--baseline", before, expected_code=1)
            self.run_python(snapshot, "verify", target, "--baseline", operator)

            # The post-operator baseline detects either stale root edits or
            # unapproved edits to the newly selected entry point.
            for path in ("README.md", ".github/README.md"):
                with self.subTest(path=path):
                    file = target / path
                    original_bytes = file.read_bytes()
                    file.write_bytes(original_bytes + b"\nUnapproved change.\n")
                    self.run_python(snapshot, "verify", target,
                                    "--baseline", operator, expected_code=1)
                    file.write_bytes(original_bytes)
                    self.run_python(snapshot, "verify", target, "--baseline", operator)


if __name__ == "__main__":
    unittest.main()
