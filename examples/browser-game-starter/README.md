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

This is an expected interaction, not a recorded browser playtest. The
automated ZIP regression below checks packaging, not JavaScript execution,
rendering, keyboard usability or screen-reader behavior.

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
It does not upload, extract untrusted files or start a browser.

Use the [game repository guide](../../guides/game-repositories.md) for separate
local and hosted first-play evidence. The example code is covered by the
repository's [MIT license](../../LICENSE).
