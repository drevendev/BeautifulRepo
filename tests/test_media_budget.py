"""Synthetic, offline regression cases for advisory media file-size budgets."""
from __future__ import annotations

import json
import os
import stat
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from media_budget import inspect  # noqa: E402


class MediaBudgetTests(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.root = Path(self.scratch.name)

    def put(self, name: str, size: int) -> None:
        file = self.root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(b"x" * size)

    def check(self, *args: str):
        return subprocess.run([sys.executable, "-I", str(ROOT / "tools/media_budget.py"),
                               "--root", str(self.root), "--format", "json", *args],
                              capture_output=True, text=True, check=False)

    def test_empty_repository_is_a_real_zero_result(self):
        result = inspect(self.root, 1024, 2048)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["files"], 0)
        self.assertEqual(result["largest"], [])

    def test_nested_images_are_counted_by_size_without_decoding(self):
        self.put("assets/icon.PNG", 8)
        self.put("doc/pic.svg", 15)
        self.put("doc/source.txt", 999)
        result = inspect(self.root, 20, 40)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["total_bytes"], 23)
        self.assertEqual(result["largest"][0], {"path": "doc/pic.svg", "bytes": 15})
        self.assertEqual(result["files"], 2)

    def test_pointer_and_untracked_image_sizes_are_local_metadata(self):
        pointer = (
            "version https://git-lfs.github.com/spec/v1\n"
            f"oid sha256:{'0' * 64}\n"
            "size 5242880\n"
        ).encode("utf-8")
        (self.root / "poster.png").write_bytes(pointer)
        self.put("local.png", 9)
        (self.root / ".gitignore").write_text("local.png\n", encoding="utf-8")
        result = inspect(self.root, 1024, 1024)
        self.assertEqual(len(pointer), 132)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["files"], 2)
        self.assertEqual(result["total_bytes"], 141)
        self.assertEqual(result["largest"][0], {"path": "poster.png", "bytes": 132})

    def test_default_and_explicit_roots_report_identical_relative_paths(self):
        self.put("cover.png", 40)
        self.put("assets/nested/icon.png", 2048)
        self.put("a/b.png", 10)
        expected = inspect(self.root, 1024, 8192 * 1024)
        for cwd, root_args in (
            (self.root, []),
            (self.root, ["--root", "."]),
            (self.root.parent, ["--root", self.root.name]),
        ):
            with self.subTest(cwd=cwd, root_args=root_args):
                run = subprocess.run(
                    [sys.executable, "-I", str(ROOT / "tools/media_budget.py"),
                     "--format", "json", "--max-file-kib", "1", *root_args],
                    cwd=cwd, capture_output=True, text=True, check=False,
                )
                self.assertEqual(run.returncode, 1, run.stderr)
                self.assertEqual(json.loads(run.stdout), expected)
        self.assertEqual(expected["findings"][0]["path"], "assets/nested/icon.png")
        self.assertEqual(
            [item["path"] for item in expected["largest"]],
            ["assets/nested/icon.png", "cover.png", "a/b.png"],
        )

    def test_single_and_total_budget_report_distinct_findings(self):
        self.put("a.png", 1200)
        self.put("b.avif", 1000)
        run = self.check("--max-file-kib", "1", "--max-total-kib", "2")
        self.assertEqual(run.returncode, 1, run.stderr)
        data = json.loads(run.stdout)
        self.assertEqual(data["status"], "findings")
        self.assertEqual([(v["rule"], v["path"]) for v in data["findings"]],
                         [("file_budget", "a.png"), ("total_budget", "")])

    def test_exact_threshold_passes(self):
        self.put("icon.webp", 1024)
        self.assertEqual(self.check("--max-file-kib", "1", "--max-total-kib", "1").returncode, 0)

    def test_ignore_dependency_directories_but_not_normal_assets(self):
        self.put("node_modules/huge.png", 3000)
        self.put(".git/objects/image.jpg", 3000)
        self.put("assets/good.jpeg", 10)
        result = inspect(self.root, 15, 15)
        self.assertEqual(result["files"], 1)
        self.assertEqual(result["status"], "ok")


    def test_ignored_dependency_directory_redirect_does_not_fail_inventory(self):
        self.put("assets/kept.png", 20)
        with tempfile.TemporaryDirectory() as elsewhere:
            outside = Path(elsewhere)
            (outside / "external.png").write_bytes(b"x" * 4096)
            for name in ("node_modules", ".venv"):
                try:
                    (self.root / name).symlink_to(outside, target_is_directory=True)
                except (OSError, NotImplementedError):
                    self.skipTest("directory symlinks unavailable")
            result = inspect(self.root, 64, 64)
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["files"], 1)
            self.assertEqual(result["total_bytes"], 20)
            self.assertEqual(result["errors"], [])

    def test_ignored_broken_directory_redirect_does_not_fail_inventory(self):
        try:
            (self.root / "node_modules").symlink_to(
                self.root / "missing-target", target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("directory symlinks unavailable")
        result = inspect(self.root, 64, 64)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["files"], 0)

    def test_symlinks_are_incomplete_and_not_followed(self):
        self.put("a.png", 100)
        try:
            (self.root / "b.png").symlink_to(self.root / "a.png")
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        data = json.loads(self.check().stdout)
        self.assertEqual(data["status"], "incomplete")
        self.assertEqual(data["files"], 1)
        self.assertTrue(any("Skipped redirect" in err for err in data["errors"]))
        self.assertEqual(self.check().returncode, 2)

    def test_directory_symlink_is_incomplete_and_does_not_escape(self):
        other = self.root / "assets"
        other.mkdir()
        self.put("assets/screenshot.png", 100)
        try:
            (self.root / "alias").symlink_to(other, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        data = json.loads(self.check().stdout)
        self.assertEqual(data["files"], 1)
        self.assertEqual(data["status"], "incomplete")

    def test_group_by_directory_is_opt_in_and_preserves_totals(self):
        self.put("cover.png", 10)
        self.put("assets/a.png", 20)
        self.put("assets/deep/b.png", 30)
        self.put("docs/x.png", 50)
        self.put("node_modules/ignored.png", 9999)
        baseline = json.loads(self.check().stdout)
        run = self.check("--group-by-directory")
        self.assertEqual(run.returncode, 0, run.stderr)
        result = json.loads(run.stdout)
        self.assertEqual(result.pop("by_directory"), [
            {"directory": "assets", "files": 2, "bytes": 50},
            {"directory": "docs", "files": 1, "bytes": 50},
            {"directory": ".", "files": 1, "bytes": 10},
        ])
        self.assertEqual(result, baseline)

    def test_extension_groups_are_opt_in_and_preserve_budget_results(self):
        for name, size in (("a.PNG", 20), ("assets/b.png", 30),
                           ("assets/c.jpeg", 50), ("d.jpg", 10),
                           ("node_modules/ignored.gif", 9000)):
            self.put(name, size)
        baseline = self.check("--group-by-directory", "--largest", "0")
        run = self.check("--group-by-directory", "--largest", "0",
                         "--group-by-extension")
        self.assertEqual(run.returncode, baseline.returncode)
        data = json.loads(run.stdout)
        self.assertEqual(data.pop("by_extension"), [
            {"extension": ".jpeg", "files": 1, "bytes": 50},
            {"extension": ".png", "files": 2, "bytes": 50},
            {"extension": ".jpg", "files": 1, "bytes": 10},
        ])
        self.assertEqual(data, json.loads(baseline.stdout))

    def test_extension_groups_keep_partial_and_missing_root_status(self):
        self.put("kept.webp", 2048)
        try:
            (self.root / "alias.png").symlink_to(self.root / "kept.webp")
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        run = self.check("--group-by-extension", "--max-file-kib", "1")
        self.assertEqual(run.returncode, 2, run.stderr)
        data = json.loads(run.stdout)
        self.assertEqual(data["status"], "incomplete")
        self.assertEqual(data["by_extension"], [
            {"extension": ".webp", "files": 1, "bytes": 2048},
        ])
        self.assertEqual(len(data["findings"]), 1)
        self.root = self.root / "missing"
        run = self.check("--group-by-extension")
        self.assertEqual(run.returncode, 2)
        self.assertEqual(json.loads(run.stdout)["by_extension"], [])

    def test_extension_group_text_keeps_budget_failure_and_empty_groups(self):
        self.assertEqual(json.loads(self.check("--group-by-extension").stdout)
                         ["by_extension"], [])
        self.put("large.SVG", 2048)
        run = subprocess.run(
            [sys.executable, "-I", str(ROOT / "tools/media_budget.py"),
             "--root", str(self.root), "--group-by-extension",
             "--max-file-kib", "1", "--largest", "0"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertIn("extension: .svg (1 files, 2048 bytes)", run.stdout)
        self.assertIn("file_budget", run.stdout)

    def test_extension_budget_is_independent_and_exact_threshold_passes(self):
        self.put("a.PNG", 600)
        self.put("nested/b.png", 600)
        self.put("c.gif", 1024)
        self.put("d.jpg", 512)
        self.put("e.jpeg", 512)
        run = self.check("--max-file-kib", "1", "--max-total-kib", "4",
                         "--max-extension-kib", "1")
        self.assertEqual(run.returncode, 1, run.stderr)
        result = json.loads(run.stdout)
        self.assertEqual(result["max_extension_bytes"], 1024)
        self.assertEqual(result["findings"], [
            {"rule": "extension_budget", "path": ".png", "bytes": 1200},
        ])
        self.assertEqual(result["by_extension"], [
            {"extension": ".png", "files": 2, "bytes": 1200},
            {"extension": ".gif", "files": 1, "bytes": 1024},
            {"extension": ".jpeg", "files": 1, "bytes": 512},
            {"extension": ".jpg", "files": 1, "bytes": 512},
        ])
        self.assertEqual(self.check("--max-extension-kib", "2").returncode, 0)
        self.assertEqual(self.check().returncode, 0)

    def test_extension_budget_coexists_with_other_findings(self):
        self.put("assets/a.png", 2048)
        run = self.check("--max-file-kib", "1", "--max-total-kib", "1",
                         "--max-directory-kib", "1", "--max-extension-kib", "1")
        self.assertEqual(run.returncode, 1, run.stderr)
        data = json.loads(run.stdout)
        self.assertEqual([finding["rule"] for finding in data["findings"]],
                         ["directory_budget", "extension_budget", "file_budget", "total_budget"])
        text_run = subprocess.run(
            [sys.executable, "-I", str(ROOT / "tools/media_budget.py"),
             "--root", str(self.root), "--max-extension-kib", "1"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(text_run.returncode, 1, text_run.stderr)
        self.assertIn("extension_budget '.png': 2048 bytes", text_run.stdout)

    def test_extension_budget_keeps_incomplete_precedence(self):
        self.put("kept.png", 2048)
        try:
            (self.root / "alias.png").symlink_to(self.root / "kept.png")
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        run = self.check("--max-extension-kib", "1")
        self.assertEqual(run.returncode, 2, run.stderr)
        data = json.loads(run.stdout)
        self.assertEqual(data["status"], "incomplete")
        self.assertEqual(data["findings"], [
            {"rule": "extension_budget", "path": ".png", "bytes": 2048},
        ])

    def test_extension_budget_missing_root_and_invalid_limits(self):
        self.assertEqual(self.check("--max-extension-kib", "1").returncode, 0)
        self.root = self.root / "missing"
        run = self.check("--max-extension-kib", "1")
        self.assertEqual(run.returncode, 2, run.stderr)
        data = json.loads(run.stdout)
        self.assertEqual(data["max_extension_bytes"], 1024)
        self.assertEqual(data["by_extension"], [])
        for value in ("0", "-1", "abc", "1000001"):
            with self.subTest(value=value):
                invalid = self.check("--max-extension-kib", value)
                self.assertEqual(invalid.returncode, 2)
                self.assertEqual(invalid.stdout, "")
        with self.assertRaises(ValueError):
            inspect(self.root, 1024, 2048, max_extension_bytes=0)

    def test_specific_extension_limits_override_fallback_and_keep_other_budgets(self):
        for name, size in (("a.GIF", 1025), ("b.png", 2048), ("c.webp", 1025),
                           ("nested/d.jpeg", 1024)):
            self.put(name, size)
        run = self.check("--max-extension-kib", "1",
                         "--extension-limit", ".PNG=2",
                         "--extension-limit", ".jpeg=1")
        self.assertEqual(run.returncode, 1, run.stderr)
        result = json.loads(run.stdout)
        self.assertEqual(result["extension_limits_bytes"], {".png": 2048, ".jpeg": 1024})
        self.assertEqual(result["max_extension_bytes"], 1024)
        self.assertEqual(result["findings"], [
            {"rule": "extension_budget", "path": ".gif", "bytes": 1025},
            {"rule": "extension_budget", "path": ".webp", "bytes": 1025},
        ])
        self.assertEqual(len(result["by_extension"]), 4)

    def test_specific_extension_limit_without_fallback_and_text_report(self):
        self.put("a.gif", 1025)
        self.put("b.png", 2048)
        run = self.check("--extension-limit", ".gif=1", "--extension-limit", ".svg=2")
        self.assertEqual(run.returncode, 1, run.stderr)
        data = json.loads(run.stdout)
        self.assertNotIn("max_extension_bytes", data)
        self.assertEqual(data["findings"], [
            {"rule": "extension_budget", "path": ".gif", "bytes": 1025},
        ])
        self.assertEqual(data["extension_limits_bytes"], {".gif": 1024, ".svg": 2048})
        text_run = subprocess.run(
            [sys.executable, "-I", str(ROOT / "tools/media_budget.py"),
             "--root", str(self.root), "--extension-limit", ".gif=1"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(text_run.returncode, 1, text_run.stderr)
        self.assertIn("extension limit: .gif (1024 bytes)", text_run.stdout)
        self.assertIn("extension_budget '.gif': 1025 bytes", text_run.stdout)

    def combined_budget_fixture(self):
        for name, size in (("assets/a.PNG", 3072), ("assets/b.gif", 1025),
                           ("c.webp", 2049)):
            self.put(name, size)
        return ("--max-file-kib", "2", "--max-total-kib", "4",
                "--max-directory-kib", "2", "--max-extension-kib", "2",
                "--extension-limit", ".png=3", "--extension-limit", ".gif=1")

    def test_combined_budgets_keep_override_and_fallback_findings_independent(self):
        run = self.check(*self.combined_budget_fixture())
        self.assertEqual(run.returncode, 1, run.stderr)
        data = json.loads(run.stdout)
        self.assertEqual(data["status"], "findings")
        self.assertEqual(data["files"], 3)
        self.assertEqual(data["total_bytes"], 6146)
        self.assertEqual(data["findings"], [
            {"rule": "directory_budget", "path": ".", "bytes": 2049},
            {"rule": "directory_budget", "path": "assets", "bytes": 4097},
            {"rule": "extension_budget", "path": ".gif", "bytes": 1025},
            {"rule": "extension_budget", "path": ".webp", "bytes": 2049},
            {"rule": "file_budget", "path": "assets/a.PNG", "bytes": 3072},
            {"rule": "file_budget", "path": "c.webp", "bytes": 2049},
            {"rule": "total_budget", "path": "", "bytes": 6146},
        ])
        self.assertEqual(data["by_directory"], [
            {"directory": "assets", "files": 2, "bytes": 4097},
            {"directory": ".", "files": 1, "bytes": 2049},
        ])
        self.assertEqual(data["by_extension"], [
            {"extension": ".png", "files": 1, "bytes": 3072},
            {"extension": ".webp", "files": 1, "bytes": 2049},
            {"extension": ".gif", "files": 1, "bytes": 1025},
        ])
        self.assertEqual(data["extension_limits_bytes"], {".gif": 1024, ".png": 3072})

    def test_combined_budgets_keep_incomplete_precedence_and_all_known_findings(self):
        flags = self.combined_budget_fixture()
        baseline = self.check(*flags)
        self.assertEqual(baseline.returncode, 1, baseline.stderr)
        data = json.loads(baseline.stdout)
        # A redirect makes the inventory incomplete without hiding known
        # violations or changing the totals of the regular files.
        try:
            (self.root / "alias.png").symlink_to(self.root / "assets/a.PNG")
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        partial = self.check(*flags)
        self.assertEqual(partial.returncode, 2, partial.stderr)
        expected = dict(data, status="incomplete", errors=["Skipped redirect: alias.png"])
        self.assertEqual(json.loads(partial.stdout), expected)

    def test_specific_extension_limits_reject_invalid_and_duplicate_input(self):
        for args in ((".gif=0",), (".unknown=1",), ("gif=1",), (".gif",),
                     (".png=1.5",), (".png=1000001",), (".gif=1", ".GIF=2")):
            with self.subTest(args=args):
                flags = [part for arg in args for part in ("--extension-limit", arg)]
                run = self.check(*flags)
                self.assertEqual(run.returncode, 2)
                self.assertEqual(run.stdout, "")
                self.assertTrue(run.stderr)
        for limits in ({".unknown": 1}, {".gif": 0}, {".GIF": 1}, {".png": True}):
            with self.subTest(limits=limits), self.assertRaises(ValueError):
                inspect(self.root, 1024, 2048, extension_limits_bytes=limits)

    def test_specific_extension_limits_keep_incomplete_result_and_empty_groups(self):
        self.root = self.root / "missing"
        run = self.check("--extension-limit", ".gif=1")
        self.assertEqual(run.returncode, 2, run.stderr)
        result = json.loads(run.stdout)
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(result["by_extension"], [])
        self.assertEqual(result["extension_limits_bytes"], {".gif": 1024})

    def test_grouped_incomplete_report_is_partial(self):
        self.put("assets/kept.png", 2048)
        try:
            (self.root / "ignored.png").symlink_to(self.root / "assets/kept.png")
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        run = self.check("--group-by-directory", "--max-file-kib", "1")
        self.assertEqual(run.returncode, 2, run.stderr)
        data = json.loads(run.stdout)
        self.assertEqual(data["status"], "incomplete")
        self.assertEqual(data["by_directory"], [
            {"directory": "assets", "files": 1, "bytes": 2048},
        ])
        self.assertEqual(data["total_bytes"], 2048)
        self.assertEqual(len(data["findings"]), 1)

    def test_grouped_missing_root_and_empty_inventory_have_empty_groups(self):
        run = self.check("--group-by-directory")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout)["by_directory"], [])
        self.root = self.root / "missing"
        run = self.check("--group-by-directory")
        self.assertEqual(run.returncode, 2, run.stderr)
        self.assertEqual(json.loads(run.stdout)["by_directory"], [])

    def test_grouped_text_output_names_directory_and_counts(self):
        self.put("assets/nested/image.png", 2048)
        run = subprocess.run(
            [sys.executable, "-I", str(ROOT / "tools/media_budget.py"),
             "--root", str(self.root), "--group-by-directory", "--max-file-kib", "1"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertIn("directory: 'assets' (1 files, 2048 bytes)", run.stdout)

    def test_largest_count_changes_only_the_displayed_list(self):
        for name, size in (("a", 8), ("b", 8), ("c", 12), ("d", 4),
                           ("e", 1100), ("f", 9), ("g", 3)):
            self.put(f"assets/{name}.png", size)
        baseline = self.check("--group-by-directory", "--max-file-kib", "1")
        self.assertEqual(baseline.returncode, 1, baseline.stderr)
        expected = json.loads(baseline.stdout)
        self.assertEqual(len(expected.pop("largest")), 5)
        ordered = ["e", "c", "f", "a", "b", "d", "g"]
        for count in (0, 1, 7, 10000):
            with self.subTest(count=count):
                run = self.check("--group-by-directory", "--max-file-kib", "1",
                                 "--largest", str(count))
                self.assertEqual(run.returncode, 1, run.stderr)
                result = json.loads(run.stdout)
                self.assertEqual([item["path"] for item in result.pop("largest")],
                                 [f"assets/{name}.png" for name in ordered[:count]])
                self.assertEqual(result, expected)

    def test_largest_zero_hides_only_text_ranking(self):
        self.put("assets/large.png", 2048)
        run = subprocess.run(
            [sys.executable, "-I", str(ROOT / "tools/media_budget.py"),
             "--root", str(self.root), "--largest", "0", "--max-file-kib", "1",
             "--group-by-directory"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertNotIn("largest:", run.stdout)
        self.assertIn("file_budget", run.stdout)
        self.assertIn("directory:", run.stdout)

    def test_largest_count_rejects_invalid_values(self):
        for value in ("-1", "10001", "abc", "1.5"):
            with self.subTest(value=value):
                run = self.check("--largest", value)
                self.assertEqual(run.returncode, 2)
                self.assertIn("largest count", run.stderr)
                self.assertEqual(run.stdout, "")
        with self.assertRaises(ValueError):
            inspect(self.root, 1024, 2048, largest_count=-1)

    def test_largest_count_keeps_incomplete_status(self):
        self.put("kept.png", 32)
        try:
            (self.root / "redirect.png").symlink_to(self.root / "kept.png")
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        run = self.check("--largest", "10000")
        self.assertEqual(run.returncode, 2, run.stderr)
        result = json.loads(run.stdout)
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(result["largest"], [{"path": "kept.png", "bytes": 32}])
        self.assertTrue(result["errors"])

    def test_invalid_budgets_are_rejected(self):
        for value in ("0", "-1", "abc", "1000001"):
            with self.subTest(value=value):
                run = self.check("--max-file-kib", value)
                self.assertEqual(run.returncode, 2)
                self.assertIn("budget must", run.stderr)

    def test_missing_root_is_not_success(self):
        self.root = self.root / "does-not-exist"
        data = json.loads(self.check().stdout)
        self.assertEqual(data["status"], "incomplete")
        self.assertEqual(self.check().returncode, 2)

    def test_order_is_deterministic_for_equal_sizes(self):
        self.put("b.gif", 40)
        self.put("a.gif", 40)
        data = json.loads(self.check().stdout)
        self.assertEqual([v["path"] for v in data["largest"]], ["a.gif", "b.gif"])

    def test_filename_with_unicode_survives_json(self):
        self.put("écran.png", 22)
        data = json.loads(self.check().stdout)
        self.assertEqual(data["largest"][0]["path"], "écran.png")

    def test_hardlinked_external_image_is_incomplete_and_not_counted(self):
        with tempfile.TemporaryDirectory() as elsewhere:
            source = Path(elsewhere) / "external.png"
            source.write_bytes(b"x" * 2048)
            try:
                (self.root / "poster.png").hardlink_to(source)
            except (OSError, NotImplementedError):
                self.skipTest("hard links unavailable")
            run = self.check()
            self.assertEqual(run.returncode, 2, run.stderr)
            data = json.loads(run.stdout)
            self.assertEqual(data["status"], "incomplete")
            self.assertEqual(data["files"], 0)
            self.assertEqual(data["total_bytes"], 0)
            self.assertTrue(any("Skipped hard-linked media entry: poster.png" in
                                error for error in data["errors"]))
            self.assertEqual(source.read_bytes(), b"x" * 2048)

    def test_hardlinked_image_inside_root_is_also_incomplete(self):
        self.put("original.png", 32)
        try:
            (self.root / "alias.png").hardlink_to(self.root / "original.png")
        except (OSError, NotImplementedError):
            self.skipTest("hard links unavailable")
        data = inspect(self.root, 1024, 1024)
        self.assertEqual(data["status"], "incomplete")
        self.assertEqual(data["files"], 0)
        self.assertEqual(len([error for error in data["errors"]
                              if "hard-linked media entry" in error]), 2)

    def test_hardlinked_non_image_does_not_block_media_inventory(self):
        with tempfile.TemporaryDirectory() as elsewhere:
            source = Path(elsewhere) / "outside.txt"
            source.write_text("not a media asset", encoding="utf-8")
            try:
                (self.root / "readme.txt").hardlink_to(source)
            except (OSError, NotImplementedError):
                self.skipTest("hard links unavailable")
            data = inspect(self.root, 1024, 1024)
            self.assertEqual(data["status"], "ok")
            self.assertEqual(data["files"], 0)

    def test_symlink_in_root_parent_is_incomplete_without_external_inventory(self):
        with tempfile.TemporaryDirectory() as elsewhere:
            external = Path(elsewhere) / "repo"
            external.mkdir()
            (external / "outside.png").write_bytes(b"x" * 4096)
            alias = self.root / "redirected_parent"
            try:
                alias.symlink_to(Path(elsewhere), target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("directory symlinks unavailable")
            indirect_root = alias / "repo"
            self.assertFalse(indirect_root.is_symlink())
            data = inspect(indirect_root, 1024, 1024)
            self.assertEqual(data["status"], "incomplete")
            self.assertEqual(data["files"], 0)
            self.assertEqual(data["total_bytes"], 0)
            run = subprocess.run(
                [sys.executable, "-I", str(ROOT / "tools/media_budget.py"),
                 "--root", str(indirect_root), "--format", "json"],
                capture_output=True, text=True, check=False)
            self.assertEqual(run.returncode, 2, run.stderr)
            self.assertEqual(json.loads(run.stdout)["files"], 0)
            self.assertEqual((external / "outside.png").read_bytes(), b"x" * 4096)

    def test_detected_windows_reparse_entries_are_incomplete(self):
        self.put("kept.png", 10)
        self.put("alias.png", 100)
        self.put("alias_dir/nested.png", 200)
        original_stat = os.stat
        for attributes, tag in ((0x400, 0), (0, 0xA00000AB)):
            with self.subTest(attributes=attributes, tag=tag):
                def modified_stat(path, *args, flags=attributes, reparse_tag=tag, **kwargs):
                    info = original_stat(path, *args, **kwargs)
                    if Path(path) in (self.root / "alias.png", self.root / "alias_dir"):
                        return SimpleNamespace(
                            st_mode=info.st_mode, st_nlink=info.st_nlink,
                            st_size=info.st_size, st_file_attributes=flags,
                            st_reparse_tag=reparse_tag,
                        )
                    return info

                with (mock.patch.object(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400, create=True),
                      mock.patch.object(os, "stat", modified_stat)):
                    result = inspect(self.root, 1024, 1024)
                self.assertEqual(result["status"], "incomplete")
                self.assertEqual(result["files"], 1)
                self.assertEqual(result["total_bytes"], 10)
                self.assertEqual(result["errors"],
                                 ["Skipped redirect: alias.png", "Skipped redirect: alias_dir"])

    def test_detected_reparse_root_parent_stops_before_descendant_stat(self):
        self.put("nested/icon.png", 32)
        original_stat = os.stat

        def modified_stat(path, *args, **kwargs):
            if Path(path) == self.root / "nested":
                raise AssertionError("descendant stat before parent preflight")
            info = original_stat(path, *args, **kwargs)
            if Path(path) == self.root:
                return SimpleNamespace(st_mode=info.st_mode, st_file_attributes=0x400,
                                       st_reparse_tag=0)
            return info

        with (mock.patch.object(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400, create=True),
              mock.patch.object(os, "stat", modified_stat)):
            result = inspect(self.root / "nested", 1024, 1024)
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(result["files"], 0)

    def test_root_symlink_is_not_followed(self):
        try:
            alias = self.root / "alias"
            alias.symlink_to(self.root, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        self.assertEqual(inspect(alias, 1024, 1024)["status"], "incomplete")


if __name__ == "__main__":
    unittest.main()
