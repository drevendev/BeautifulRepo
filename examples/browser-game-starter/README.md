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
Ten unsuccessful moves end the attempt. Winning or losing moves focus to
Restart; activating Restart returns focus to switch 1. Reloading starts over: no saves,
network APIs or accounts. Stop the local server with Ctrl+C.

The HTTP launch above is still an expected interaction, not a recorded
HTTP browser playtest. The optional interaction smoke below executes the
same game JavaScript in a real browser. Its optional HTTP mode below is a
reproduction command, not an observed successful launch.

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

By default the smoke loads the two reviewed files into an in-memory document
and aborts page network requests. An attempted real loopback HTTP navigation was blocked
by the browser environment. This is real browser DOM/keyboard interaction
evidence, **not** evidence of the exported ZIP opening over HTTP, browser
refresh or persistence, fullscreen, mobile hardware, visual accessibility,
screen-reader behavior or itch.io playback. Run the separate local and
hosted checks before claiming an exported build is playable.

**Additional observation, 2026-12-12:** Linux, Python 3.13.5, Playwright 1.57.0,
Chromium 144.0.7559.96, the same 375 × 667 viewport. The strengthened
in-memory smoke failed against the original game script at
[the inspected revision](https://github.com/drevendev/BeautifulRepo/commit/abeb8ccb9a8720afc93436bee20ff7f2a65f39b4)
because disabling the winning switch lost keyboard focus. After the repair,
keyboard-only win, restart with Enter, loss with ten Enter presses and restart
with Space passed, including focus recovery and disabled/enabled checks.
The original HTTP-export attempt was still blocked by browser policy; these
observations do not establish HTTP play, assistive-technology behavior or full
accessibility conformance.

### Narrow layout and theme evidence

**Observed 2026-12-14:** Linux, Python 3.13.5, Playwright 1.57.0 and
Chromium 144.0.7559.96. In-memory DOM measurement of the
[previous page](https://github.com/drevendev/BeautifulRepo/blob/36642fb4fc0ef9e4161cfd83d33c8140efde043e/examples/browser-game-starter/build/index.html)
at 320 CSS px found a smallest button height of 21 px, a 1 px automatic
focus outline and identical light page colors under both color preferences.
The responsive revision retains native controls, adds a wrapping grid,
a minimum button height of 2.75 rem, system light/dark colors and a
3 px focus-visible outline. The two-file export and game logic are unchanged.

At 320 CSS px with the browser's default font size, both color preferences
showed a smallest button height of 44 px, a 3 px solid focus outline on
the first switch, and no document-level horizontal overflow. Chromium
reported a white background in light mode and RGB(18, 18, 18) in dark
mode. The strengthened smoke rejected the previous page and passed
the revised page at 320 and 375 CSS px, in both light and dark modes,
including the existing keyboard win, loss and restart sequence.

To repeat one narrow dark-mode scenario, from the repository root:

```sh
python -I examples/browser-game-starter/browser_smoke.py --width 320 --color-scheme dark
```

The optional smoke checks initial button height and overflow, plus the
first switch's visible keyboard-focus style. These are local design
assertions, not a WCAG conformance test or a device/zoom test. The trial
used three reconstructed source files: the old page, game script and
smoke were verified against Git blob IDs, then the page and smoke
were revised and tested locally. No full checkout was run.

The smoke also switches between both color preferences before play, checks
the active media query, verifies that both computed page colors change and
that foreground and background are not identical, then restores the requested
preference. This is a targeted regression for this starter's native-theme
design, not a requirement for every accessible page or a contrast-ratio test.
It does not establish readability, control-state contrast or accessibility
conformance.

**Additional observation, 2026-12-14:** the theme-check helper passed with
the current HTML (verified by Git blob ID) at 320 and 375 CSS px, starting
in either preference, in Chromium 144.0.7559.96 on Linux. It rejected four
deliberate style mutations: forced light, forced dark, fixed foreground
and identical foreground/background. The requested media preference was
restored after successful and rejected checks. This isolated browser test
did not execute the full game smoke or navigate over HTTP.

### Individual lamp state evidence

The aggregate lit count alone cannot establish that the text on each switch
describes the right lamp. The smoke now checks all five ordered labels at
startup, after switch 1, at victory, after both restarts and at exhaustion.

**Observed 2026-12-25:** Linux, Python 3.13.5, Playwright 1.57.0 and
Chromium 144.0.7559.96. The HTML, JavaScript and original smoke were
reconstructed from [source revision](https://github.com/drevendev/BeautifulRepo/tree/60032d72002b55cc50b46de82d398fb7fa8f13c6/examples/browser-game-starter)
and verified against their Git blob IDs. The enhanced smoke passed in-memory
at 320 and 375 CSS px, starting in each color preference (four runs).
In a disposable mutation, the displayed state was shifted one lamp while
the underlying game and aggregate status remained unchanged. The original
smoke passed; the enhanced smoke rejected the wrong labels after switch 1.
The mutation was discarded. This checks visible DOM text, not screen-reader
announcements or full accessibility conformance.

A separate attempt using the unmodified HTTP-export smoke on the same
source was blocked at browser navigation by `ERR_BLOCKED_BY_ADMINISTRATOR`.
No HTTP browser-play result is claimed, and no policy bypass was attempted.

To attempt a browser run of the actual ZIP in an environment that permits
loopback browser navigation:

```sh
python -I examples/browser-game-starter/browser_smoke.py --http-export
```

This mode packages the trusted example, stages only its two reviewed members,
serves `/export/index.html` on an ephemeral loopback port, checks HTTP 200 and
exact response bytes for both resources, and runs the same interaction assertions.
It does not inject the game script. Other page requests are blocked. The server
and temporary directory are cleaned up on exit. A browser navigation policy
failure is not a PASS; do not fall back silently to the in-memory mode.
**HTTP browser execution remains unverified.** No hosted playback is claimed.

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
A separate test uses the optional smoke's export-server helper (without Playwright)
to write only the two reviewed ZIP members beneath an `/export/` subdirectory,
serve that disposable directory on an ephemeral loopback port,
and compare the HTTP 200 page and script response bodies with the source bytes.
**Observed locally 2026-11-29:** the HTTP and relative-script tests passed
against the two checked-in source files reconstructed by Git blob ID. This is
HTTP response evidence, not browser navigation or JavaScript execution over HTTP.
The tests do not upload, extract untrusted archives or start a browser.

Use the [game repository guide](../../guides/game-repositories.md) for separate
local and hosted first-play evidence. The example code is covered by the
repository's [MIT license](../../LICENSE).
