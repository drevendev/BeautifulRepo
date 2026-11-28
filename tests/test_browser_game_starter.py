"""Package the exact checked-in browser example; no browser claims."""
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "examples" / "browser-game-starter" / "build"
MEMBERS = ["index.html", "assets/game.js"]
ARCHIVE_NAMES = ["index.html", "assets/", "assets/game.js"]


class BrowserGameStarterTests(unittest.TestCase):
    def test_documented_archive_passes_preflight(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "lantern-row.zip"
            package = subprocess.run(
                [sys.executable, "-I", "-m", "zipfile", "-c", str(archive), "index.html", "assets"],
                cwd=BUILD, capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(package.returncode, 0, package.stderr)
            with zipfile.ZipFile(archive) as zipped:
                self.assertEqual(zipped.namelist(), ARCHIVE_NAMES)
                for member in MEMBERS:
                    self.assertEqual(zipped.read(member), (BUILD / member).read_bytes())
            preflight = subprocess.run(
                [sys.executable, "-I", str(ROOT / "tools" / "itch_html5_zip.py"),
                 str(archive)],
                cwd=ROOT, capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(preflight.returncode, 0, preflight.stdout + preflight.stderr)

    def test_page_references_the_packaged_relative_script(self):
        from html.parser import HTMLParser

        class Scripts(HTMLParser):
            def __init__(self):
                super().__init__()
                self.sources = []

            def handle_starttag(self, tag, attrs):
                if tag == "script":
                    self.sources.append(dict(attrs).get("src"))

        parser = Scripts()
        parser.feed((BUILD / "index.html").read_text(encoding="utf-8"))
        self.assertEqual(parser.sources, ["./assets/game.js"])


if __name__ == "__main__":
    unittest.main()
