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
    def run_python(self, *args, input_text=None):
        result = subprocess.run(
            [sys.executable, "-I", *map(str, args)],
            input=input_text, capture_output=True, text=True,
            check=False, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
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


if __name__ == "__main__":
    unittest.main()
