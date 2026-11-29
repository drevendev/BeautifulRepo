"""Optional browser interaction smoke for the trusted Lantern Row example."""
import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium-executable", help="Use an installed Chromium binary")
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
    with sync_playwright() as playwright:
        options = {"executable_path": args.chromium_executable} if args.chromium_executable else {}
        browser = playwright.chromium.launch(timeout=15000, **options)
        try:
            page = browser.new_page(viewport={"width": 375, "height": 667})
            page.set_default_timeout(5000)
            page.route("**/*", lambda route: route.abort())
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.set_content(html, timeout=10000)
            page.add_script_tag(content=script)
            status = page.get_by_role("status")
            switches = page.locator("[data-switch]")
            expect(status).to_have_text("0/5 lit; 0/10 moves.")
            expect(switches).to_have_count(5)
            page.keyboard.press("Tab")
            expect(switches.nth(0)).to_be_focused()
            page.keyboard.press("Enter")
            expect(status).to_have_text("2/5 lit; 1/10 moves.")
            for _ in range(3):
                page.keyboard.press("Tab")
            expect(switches.nth(3)).to_be_focused()
            page.keyboard.press("Space")
            expect(status).to_have_text("5/5 lit; 2/10 moves. You win!")
            for switch in switches.all():
                expect(switch).to_be_disabled()
            restart = page.get_by_role("button", name="Restart")
            restart.click()
            expect(status).to_have_text("0/5 lit; 0/10 moves.")
            for _ in range(10):
                switches.nth(0).click()
            expect(status).to_have_text("0/5 lit; 10/10 moves. No moves left. Restart to try again.")
            for switch in switches.all():
                expect(switch).to_be_disabled()
            restart.click()
            expect(status).to_have_text("0/5 lit; 0/10 moves.")
            for switch in switches.all():
                expect(switch).to_be_enabled()
            if errors:
                raise RuntimeError(f"JavaScript errors: {errors}")
            print(f"PASS: Chromium {browser.version}; keyboard win, restart, loss and restart")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
