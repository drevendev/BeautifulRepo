"""Check the packaged browser example and its HTTP bytes; no browser claims."""
from functools import partial
from http.client import HTTPConnection
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from threading import Thread
from urllib.parse import urljoin
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "examples" / "browser-game-starter" / "build"
MEMBERS = ["index.html", "assets/game.js"]
ARCHIVE_NAMES = ["index.html", "assets/", "assets/game.js"]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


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
        with tempfile.TemporaryDirectory() as directory:
            staging = Path(directory)
            archive = staging / "lantern-row.zip"
            self.package(archive)
            published = staging / "site" / "export"
            (published / "assets").mkdir(parents=True)
            with zipfile.ZipFile(archive) as zipped:
                self.assertEqual(zipped.namelist(), ARCHIVE_NAMES)
                # Write only fixed, reviewed members, never extract an arbitrary archive.
                for member in MEMBERS:
                    (published / member).write_bytes(zipped.read(member))
            with HTTPServer(
                ("127.0.0.1", 0), partial(QuietHandler, directory=str(published.parent))
            ) as server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    host, port = server.server_address
                    page = "/export/index.html"
                    script = urljoin(page, "./assets/game.js")
                    for path, member in zip((page, script), MEMBERS, strict=True):
                        with self.subTest(path=path):
                            conn = HTTPConnection(host, port, timeout=5)
                            try:
                                conn.request("GET", path)
                                response = conn.getresponse()
                                self.assertEqual(response.status, 200)
                                self.assertEqual(response.read(), (BUILD / member).read_bytes())
                            finally:
                                conn.close()
                finally:
                    server.shutdown()
                    thread.join(timeout=5)
                    self.assertFalse(thread.is_alive())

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
