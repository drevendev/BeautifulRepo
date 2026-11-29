# Lantern Row: browser export starter

This is a local, source-only browser variant of the [terminal puzzle](../game-starter/README.md), with no third-party assets or runtime packages.
It is not a published itch.io game.

## First play to verify

From the repository root, serve just this example on loopback:

```sh
python -m http.server 8000 --bind 127.0.0.1 --directory examples/browser-game-starter
```

Open http://127.0.0.1:8000/build/index.html in a browser. Choose switches 1 and 4
with a mouse or the native buttons' keyboard activation. The intended result
is "5/5 lit; 2/10 moves. You win!". Choose Restart to return to five dark lamps.
Ten unsuccessful moves end the attempt. Reloading starts over: no saves,
network APIs or accounts. Stop the local server with Ctrl+C.

The HTTP launch above is still an expected interaction, not a recorded
HTTP browser playtest. The optional interaction smoke below executes the
same game JavaScript in a real browser without testing that launch route.

## Optional browser interaction smoke

For this trusted example only, run the [interaction smoke](browser_smoke.py)
from the repository root with Playwright and Chromium already installed in
a disposable Python environment:

```sh
python -I examples/browser-game-starter/browser_smoke.py
```

The command uses Playwright's installed Chromium by default; optionally pass
`--chromium-executable` with the path to an installed Chromium binary. See
[Playwright's Python installation guide](https://playwright.dev/python/docs/intro)
for setup if dependency downloads are authorized. This is optional and adds
no dependency to BeautifulRepo's standard-library tools or default CI.

**Observed 2026-11-29:** Linux, Python 3.13, Playwright 1.57.0, Chromium
144.0.7559.96, 375 × 667 CSS-pixel viewport. The exact HTML and JavaScript
from [source commit](https://github.com/drevendev/BeautifulRepo/commit/bf75275cd99e791a82bce1c7dc9519baa8b5b124)
were checked against their Git blob IDs. The smoke passed:

- Tab to switch 1 and activate with Enter; Tab to switch 4 and activate with
  Space; check the two-move win and disabled switches.
- Restart, click switch 1 ten times, check the loss and disabled switches,
  then restart and check that all switches are enabled.
- Check for uncaught JavaScript errors.

The smoke loads the two reviewed files into an in-memory document and aborts
page network requests. An attempted real loopback HTTP navigation was blocked
by the browser environment. This is real browser DOM/keyboard interaction
evidence, **not** evidence of the exported ZIP opening over HTTP, browser
refresh or persistence, fullscreen, mobile hardware, visual accessibility,
screen-reader behavior or itch.io playback. Run the separate local and
hosted checks before claiming an exported build is playable.

## Package the actual build, not the enclosing folder

In a disposable checkout, from the repository root:

```sh
cd examples/browser-game-starter/build
python -m zipfile -c ../lantern-row.zip index.html assets
cd ../../..
python -I tools/itch_html5_zip.py examples/browser-game-starter/lantern-row.zip
```

Python's ZIP creation command replaces an existing archive at that location.
Use a fresh output name if retaining an earlier build. Do not commit the
generated ZIP. The checked-in build contains exactly two files: `index.html` at archive root
and `assets/game.js` below it (plus the `assets/` directory entry). Pass the
`assets` directory rather than the individual `assets/game.js` path: Python's
ZIP CLI strips the parent directory of individually named files. The regression
checks the exact archive layout, so unexpected extra files fail the test. The script uses a relative
path, so the enclosing HTTP directory can change without changing that URL.

The expected preflight exit is 0; it only verifies the archive metadata.
Record an actual run before using the result as publication evidence.

```sh
python -m unittest discover -s tests -p 'test_browser_game_starter.py' -v
```

The regression creates an archive in a temporary directory, verifies the
exact member names and bytes, and runs BeautifulRepo's actual preflight.
A separate test writes only the two reviewed ZIP members beneath an `/export/`
subdirectory, serves that disposable directory on an ephemeral loopback port,
and compares the HTTP 200 page and script response bodies with the source bytes.
**Observed locally 2026-11-29:** the HTTP and relative-script tests passed
against the two checked-in source files reconstructed by Git blob ID. This is
HTTP response evidence, not browser navigation or JavaScript execution over HTTP.
The tests do not upload, extract untrusted archives or start a browser.

Use the [game repository guide](../../guides/game-repositories.md) for separate
local and hosted first-play evidence. The example code is covered by the
repository's [MIT license](../../LICENSE).
