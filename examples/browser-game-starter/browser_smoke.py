"""Optional browser interaction smoke for the trusted Lantern Row example."""
import argparse
from contextlib import ExitStack, contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Thread
import zipfile


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


@contextmanager
def serve_export(build):
    """Package the trusted example and serve only its two reviewed ZIP members."""
    with tempfile.TemporaryDirectory() as directory:
        staging = Path(directory)
        archive = staging / "lantern-row.zip"
        subprocess.run(
            [sys.executable, "-I", "-m", "zipfile", "-c", str(archive), "index.html", "assets"],
            cwd=build, check=True, capture_output=True, timeout=30,
        )
        published = staging / "site" / "export"
        (published / "assets").mkdir(parents=True)
        with zipfile.ZipFile(archive) as zipped:
            if zipped.namelist() != ["index.html", "assets/", "assets/game.js"]:
                raise RuntimeError("Unexpected export members")
            for member in ("index.html", "assets/game.js"):
                (published / member).write_bytes(zipped.read(member))
        with ThreadingHTTPServer(
            ("127.0.0.1", 0), partial(QuietHandler, directory=str(published.parent))
        ) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                yield f"http://127.0.0.1:{server.server_port}/export/index.html"
            finally:
                server.shutdown()
                thread.join(timeout=5)
                if thread.is_alive():
                    raise RuntimeError("HTTP server did not stop")


def check_theme(page, requested):
    """Check both color preferences and restore the requested one for play."""
    samples = {}
    try:
        for scheme in ("light", "dark"):
            page.emulate_media(color_scheme=scheme)
            samples[scheme] = page.evaluate("""() => {
                const body = getComputedStyle(document.body);
                return {
                    dark: matchMedia('(prefers-color-scheme: dark)').matches,
                    background: body.backgroundColor,
                    foreground: body.color,
                };
            }""")
            sample = samples[scheme]
            if sample["dark"] != (scheme == "dark"):
                raise RuntimeError(f"Unexpected color preference: {scheme}: {sample}")
            if sample["background"] == sample["foreground"]:
                raise RuntimeError(f"Identical page colors: {scheme}: {sample}")
        if any(samples["light"][key] == samples["dark"][key]
               for key in ("background", "foreground")):
            raise RuntimeError(f"Page colors did not respond to both preferences: {samples}")
    finally:
        page.emulate_media(color_scheme=requested)


def check_lamp_labels(expect, switches, lit):
    """Assert individual readable state, not just the aggregate lit count."""
    expect(switches).to_have_text([
        f"Switch {index} — {'lit' if index in lit else 'dark'}"
        for index in range(1, 6)
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium-executable", help="Use an installed Chromium binary")
    parser.add_argument("--http-export", action="store_true", help="Play the actual ZIP over loopback HTTP")
    parser.add_argument("--color-scheme", choices=("light", "dark"), default="light")
    parser.add_argument("--width", type=int, choices=(320, 375), default=375)
    args = parser.parse_args()
    from playwright.sync_api import expect, sync_playwright

    build = Path(__file__).resolve().parent / "build"
    html = (build / "index.html").read_text(encoding="utf-8")
    script = (build / "assets/game.js").read_text(encoding="utf-8")
    tag = '<script src="./assets/game.js" defer></script>'
    if html.count(tag) != 1:
        raise RuntimeError("Expected exactly one external game script")
    # Load the reviewed files into an in-memory document. This intentionally
    # does not test HTTP navigation, asset URLs or the actual exported ZIP.
    html = html.replace(tag, "")
    with ExitStack() as stack:
        url = stack.enter_context(serve_export(build)) if args.http_export else None
        playwright = stack.enter_context(sync_playwright())
        options = {"executable_path": args.chromium_executable} if args.chromium_executable else {}
        browser = playwright.chromium.launch(timeout=15000, **options)
        try:
            page = browser.new_page(
                viewport={"width": args.width, "height": 667}, color_scheme=args.color_scheme,
            )
            page.set_default_timeout(5000)
            script_url = url.rsplit("/", 1)[0] + "/assets/game.js" if url else None
            allowed = {url, script_url} if url else set()
            page.route("**/*", lambda route: route.continue_()
                       if route.request.url in allowed else route.abort())
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            if url:
                with page.expect_response(lambda response: response.url == script_url) as asset:
                    response = page.goto(url, timeout=10000)
                if response is None or response.status != 200 or asset.value.status != 200:
                    raise RuntimeError("Expected HTTP 200 for both export members")
                if response.body() != (build / "index.html").read_bytes():
                    raise RuntimeError("Unexpected HTML response bytes")
                if asset.value.body() != (build / "assets/game.js").read_bytes():
                    raise RuntimeError("Unexpected JavaScript response bytes")
            else:
                page.set_content(html, timeout=10000)
                page.add_script_tag(content=script)
            check_theme(page, args.color_scheme)
            status = page.get_by_role("status")
            switches = page.locator("[data-switch]")
            expect(status).to_have_text("0/5 lit; 0/10 moves.")
            expect(switches).to_have_count(5)
            check_lamp_labels(expect, switches, set())
            layout = page.evaluate("""() => ({
                width: document.documentElement.scrollWidth,
                viewport: innerWidth,
                minHeight: Math.min(...Array.from(document.querySelectorAll('button'),
                    button => button.getBoundingClientRect().height)),
            })""")
            if layout["width"] > layout["viewport"] or layout["minHeight"] < 44:
                raise RuntimeError(f"Unexpected button layout: {layout}")
            page.keyboard.press("Tab")
            expect(switches.nth(0)).to_be_focused()
            expect(switches.nth(0)).to_have_css("outline-width", "3px")
            expect(switches.nth(0)).to_have_css("outline-style", "solid")
            page.keyboard.press("Enter")
            expect(status).to_have_text("2/5 lit; 1/10 moves.")
            check_lamp_labels(expect, switches, {1, 2})
            for _ in range(3):
                page.keyboard.press("Tab")
            expect(switches.nth(3)).to_be_focused()
            page.keyboard.press("Space")
            expect(status).to_have_text("5/5 lit; 2/10 moves. You win!")
            check_lamp_labels(expect, switches, {1, 2, 3, 4, 5})
            for switch in switches.all():
                expect(switch).to_be_disabled()
            restart = page.get_by_role("button", name="Restart")
            expect(restart).to_be_focused()
            page.keyboard.press("Enter")
            expect(status).to_have_text("0/5 lit; 0/10 moves.")
            check_lamp_labels(expect, switches, set())
            expect(switches.nth(0)).to_be_focused()
            # Exercise each switch twice, returning to darkness between pairs.
            # The ten moves exhaust the budget without winning.
            for index, lit in enumerate(({1, 2}, {1, 2, 3}, {2, 3, 4}, {3, 4, 5}, {4, 5})):
                if index:
                    page.keyboard.press("Tab")
                expect(switches.nth(index)).to_be_focused()
                page.keyboard.press("Enter")
                expect(status).to_have_text(f"{len(lit)}/5 lit; {2 * index + 1}/10 moves.")
                check_lamp_labels(expect, switches, lit)
                page.keyboard.press("Enter")
                check_lamp_labels(expect, switches, set())
                if index < 4:
                    expect(status).to_have_text(f"0/5 lit; {2 * index + 2}/10 moves.")
            expect(status).to_have_text("0/5 lit; 10/10 moves. No moves left. Restart to try again.")
            check_lamp_labels(expect, switches, set())
            for switch in switches.all():
                expect(switch).to_be_disabled()
            expect(restart).to_be_focused()
            page.keyboard.press("Space")
            expect(status).to_have_text("0/5 lit; 0/10 moves.")
            check_lamp_labels(expect, switches, set())
            expect(switches.nth(0)).to_be_focused()
            for switch in switches.all():
                expect(switch).to_be_enabled()
            if errors:
                raise RuntimeError(f"JavaScript errors: {errors}")
            mode = "ZIP over HTTP" if url else "in-memory document"
            print(f"PASS: Chromium {browser.version}; {mode}; theme response, lamp labels, keyboard win, loss, restarts and focus recovery")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
