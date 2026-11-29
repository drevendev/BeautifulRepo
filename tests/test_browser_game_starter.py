"""Check the packaged browser example and its HTTP bytes; no browser claims."""
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import urljoin, urlsplit
import runpy
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "examples" / "browser-game-starter" / "build"
MEMBERS = ["index.html", "assets/game.js"]
ARCHIVE_NAMES = ["index.html", "assets/", "assets/game.js"]


class BrowserGameStarterTests(unittest.TestCase):
    def package(self, archive):
        package = subprocess.run(
            [sys.executable, "-I", "-m", "zipfile", "-c", str(archive), "index.html", "assets"],
            cwd=BUILD, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(package.returncode, 0, package.stderr)

    def test_documented_archive_passes_preflight(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "lantern-row.zip"
            self.package(archive)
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

    def test_packaged_page_and_script_are_served_under_subdirectory(self):
        smoke = runpy.run_path(str(BUILD.parent / "browser_smoke.py"))
        with smoke["serve_export"](BUILD) as url:
            target = urlsplit(url)
            self.assertEqual(target.hostname, "127.0.0.1")
            self.assertEqual(target.path, "/export/index.html")
            script = urljoin(target.path, "./assets/game.js")
            for path, member in zip((target.path, script), MEMBERS, strict=True):
                with self.subTest(path=path):
                    conn = HTTPConnection(target.hostname, target.port, timeout=5)
                    try:
                        conn.request("GET", path)
                        response = conn.getresponse()
                        self.assertEqual(response.status, 200)
                        self.assertEqual(response.read(), (BUILD / member).read_bytes())
                    finally:
                        conn.close()
            conn = HTTPConnection(target.hostname, target.port, timeout=5)
            try:
                conn.request("GET", "/lantern-row.zip")
                self.assertEqual(conn.getresponse().status, 404)
            finally:
                conn.close()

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
