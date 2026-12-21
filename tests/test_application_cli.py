"""Exercise the Pocket Board README command in a real child process."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from urllib.error import HTTPError
from urllib.request import ProxyHandler, build_opener

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "application-starter"


class ApplicationCLITests(unittest.TestCase):
    def test_preview_url_serves_documented_first_success(self):
        fixture = EXAMPLE / "data" / "tasks.json"
        stylesheet = EXAMPLE / "style.css"
        before = (fixture.read_bytes(), stylesheet.read_bytes())
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "stdout.txt"
            with output.open("wb") as stdout:
                with subprocess.Popen(
                    [sys.executable, "app.py", "--port", "0"], cwd=EXAMPLE,
                    stdout=stdout, stderr=subprocess.DEVNULL,
                ) as process:
                    try:
                        deadline = time.monotonic() + 15
                        while time.monotonic() < deadline:
                            line = output.read_bytes()
                            if line.endswith(b"\n"):
                                break
                            if process.poll() is not None:
                                self.fail("Preview exited before announcing a URL")
                            time.sleep(0.05)
                        else:
                            self.fail("Preview URL was not announced within 15 seconds")
                        match = re.fullmatch(
                            rb"Local preview: (http://127\.0\.0\.1:([0-9]+)/)\r?\n", line,
                        )
                        self.assertIsNotNone(match)
                        self.assertTrue(1 <= int(match[2]) <= 65535)
                        origin = match[1].decode("ascii")
                        opener = build_opener(ProxyHandler({}))
                        for suffix, summary in (("", "5</strong> tasks · <strong>15"),
                                                ("?status=open", "3</strong> tasks · <strong>12")):
                            with self.subTest(suffix=suffix), opener.open(origin + suffix, timeout=5) as reply:
                                self.assertEqual(reply.status, 200)
                                self.assertIn(summary, reply.read().decode("utf-8"))
                        with opener.open(origin + "health", timeout=5) as reply:
                            self.assertEqual(reply.status, 200)
                            self.assertEqual(reply.read(), b"ok\n")
                        with opener.open(origin + "style.css", timeout=5) as reply:
                            self.assertEqual(reply.status, 200)
                            self.assertEqual(reply.read(), before[1])
                        with self.assertRaises(HTTPError) as error:
                            opener.open(origin + "?status=unknown", timeout=5)
                        with error.exception as reply:
                            self.assertEqual(reply.code, 400)
                            self.assertEqual(reply.read(), b"Invalid filter\n")
                    finally:
                        if process.poll() is None:
                            process.terminate()
                            try:
                                process.wait(timeout=5)
                            except subprocess.TimeoutExpired:
                                process.kill()
                                process.wait(timeout=5)
        self.assertEqual((fixture.read_bytes(), stylesheet.read_bytes()), before)

    def test_missing_fixture_cli_does_not_announce_a_url(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("app.py", "style.css"):
                shutil.copyfile(EXAMPLE / name, root / name)
            result = subprocess.run(
                [sys.executable, "app.py", "--port", "0"], cwd=root,
                capture_output=True, timeout=15, check=False,
            )
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, b"")
            self.assertEqual(result.stderr.decode("utf-8").splitlines(), [
                "Pocket Board: sample data or stylesheet unavailable; restore the example files.",
            ])
            self.assertEqual(sorted(p.name for p in root.iterdir()), ["app.py", "style.css"])
