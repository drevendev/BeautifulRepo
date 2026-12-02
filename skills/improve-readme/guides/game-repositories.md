# Game repositories: prove the first play

A game README serves two audiences. A player wants a real build and a reason to
try it; a contributor wants reproducible source and clear rights to reuse it.
A Git repository is not evidence that a hosted game launches, and a store page
is not proof that the linked source can rebuild its binary.

A small, directly runnable contrast is the [Lantern Row terminal game](https://github.com/drevendev/BeautifulRepo/blob/master/examples/game-starter/README.md):
it has a first-win transcript, a negative input path, deterministic Python tests
and explicit no-hosted-build boundaries. It is **not** a browser game, a
released executable or evidence of an itch.io upload. For games with actual
published builds, verify those independently.

## Show a player one verified minute

Put these answers near the top, before build-tool detail:

1. **Action and platform:** what the player does, on which platform, and
   whether this is a prototype, demo, shipped game or archived project.
2. **Launch route:** the specific browser URL or platform-specific download,
   the *observed* launch result, build ID and date tested. If there is no
   playable build, say **source only**.
3. **Gameplay evidence:** an actual current-build screenshot or short captioned
   capture. Describe the important state and player action in text, including
   a useful image alternative.
4. **First minute:** controls, immediate goal, expected result, restart/quit,
   and whether progress survives a browser refresh.
5. **Limitations:** tested devices/OS/browser, offline/network behavior,
   account requirements, known input/accessibility gaps and missing tests.

**Illustrative wording (fictional, not a shipped game).**

Before: "The ultimate fantasy puzzle — play now!"

After: "Sort six lanterns before the timer expires. Use the arrow keys to
swap neighbors; press R to restart. This five-minute browser prototype
does not save progress."

The second version enables a decision; no user testing is claimed.

## Separate a playable build from a reproducible source build

For a *clean checkout at a named commit*, document the tested game-engine
and runtime versions, dependency/setup steps, build command, first launch,
expected screen and test command. State which platforms were actually run.
A passing unit test or README-link check is **not** a browser/device test
or evidence that an external demo, store download or multiplayer server works.

Track the relationship between a Git commit, a GitHub tag/release, an
itch.io upload and a playable build. These are distinct artifacts and
events. Say which build the current screenshot and changelog describe;
do not silently reuse old captures as new-version gameplay.

## Keep first-play transcripts in sync

If a game README includes a copyable terminal transcript, **test the Markdown
block against actual process output**. Testing an identical string copied
into a test does not catch a stale README. For [Lantern Row](https://github.com/drevendev/BeautifulRepo/blob/master/tests/test_game_starter.py),
the tests extract the documented success and invalid-input fenced blocks,
assert the commands are fixed reviewed invocations, then compare decoded
stdout and stderr text with `python -I` subprocess output and exit codes.
The test harness normalizes platform line endings; it does not make raw
terminal-byte or rendering claims. Never execute arbitrary shell commands
extracted from untrusted documentation.

This verifies **documented text for the source-only Python example**, not
a store build, a visual screenshot, platform compatibility or a real player's
experience. If actual output changes, update the documentation intentionally
alongside the code and let CI expose drift.

## Preflight an itch.io HTML5 ZIP without uploading it

The [official itch.io HTML5 upload guide](https://itch.io/docs/creators/html5)
(reviewed **2026-11-20**) requires a multi-file browser game to be supplied as
a ZIP with **`index.html` at the archive root**, with filenames treated as
case-sensitive. itch.io documents limits of **1,000 files**, **240 characters
per member path**, **500 MB total extracted content** and **200 MB per extracted
file**. A self-contained single HTML file may instead be uploaded directly;
this ZIP checker intentionally does not cover that route.

From a BeautifulRepo checkout, inspect the *actual exported ZIP* before
uploading it:

```sh
python -I tools/itch_html5_zip.py path/to/game.zip
python -I tools/itch_html5_zip.py path/to/game.zip --format json
```

The [offline preflight](https://github.com/drevendev/BeautifulRepo/blob/master/tools/README.md#preflight-a-browser-game-zip-for-itchio)
reports a missing, zero-byte or mis-cased root entry point, member count/length/size
limits, duplicate paths, file/directory collisions and conservative
unsafe-path/special-file findings. A directory marker may end with one `/`;
repeated trailing separators such as `assets//` are a local unsafe-path finding,
not a new itch.io rule. It also rejects control characters in
member paths (a local portability policy, not a separate itch.io limit).
The same conservative portability check warns when ZIP members use
compression methods other than Store or Deflate (including BZIP2, LZMA,
Zstandard and unrecognized methods). Python's
[ZIP documentation](https://docs.python.org/3/library/zipfile.html) notes
cross-tool compatibility limits; this is a local check, not an itch.io rule.
It also reports Windows-reserved names
(`NUL.txt`, `COM¹.json`), invalid filename punctuation, trailing dots/spaces
and case-only path collisions that may overwrite assets on case-insensitive
filesystems. See [Microsoft's file naming rules](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file)
(reviewed **2026-11-21**). These **are not additional itch.io limits**:
a game may run on itch.io yet be awkward or impossible to unpack or edit
on a typical Windows checkout.
It also rejects a root `index.html` declared as a Unix directory despite
lacking a trailing slash, and reports conflicting file/directory metadata
instead of mistaking that entry for a working page.
A file named `assets` cannot coexist with `assets/game.js`, which needs
`assets` to be a directory. Explicit directory entries may be omitted.
It also reports legacy non-ASCII member names without the ZIP UTF-8 flag,
which can behave differently across ZIP readers; a malformed UTF-8 member
makes inspection **incomplete**. Re-export with UTF-8 filenames rather
than treating a successful local extraction as a portable upload.
Exit **0** means these ZIP *metadata* checks passed, **1** reports findings,
and **2** means the input could not be inspected. It does **not** unpack
assets, follow links, parse HTML/JS/CSS, verify ZIP member checksums, upload
anything or test the game. Its sizes use decimal MB for a conservative
interpretation of itch.io's published thresholds.

Then separately test the uploaded **iframe build** in the actual itch.io
preview. The provider warns that leading `/` asset URLs escape the game's
hosted subdirectory, path case mismatches may work locally but fail on its
case-sensitive server, and external assets need HTTPS. Record the launch
result and console/network failures. Test resizing/fullscreen and save
behavior with the real build; mark **Mobile Friendly** only when tested on
mobile. A green archive preflight is not a working-browser certification.

## Rehearse a browser build under a subdirectory

A local development server at the origin root can hide broken asset URLs.
Before an authorized upload, copy the **trusted, freshly exported** build
into a disposable directory such as `staging/build/`, with `index.html`
inside `build/`. Do not serve a repository root, home directory, secrets,
untrusted archives or unrelated files. Do not execute somebody else's build
as part of a documentation review.

With Python 3.11+ installed, serve only this staging directory on loopback
(from its parent):

```sh
python -m http.server 8000 --bind 127.0.0.1 --directory staging
```

Open `http://127.0.0.1:8000/build/index.html` in a disposable browser
profile, with developer tools open. Use a different free port if needed.
Stop the server with Ctrl+C afterwards. This is a local development server,
not a production host.

For example, if `build/assets/game.js` exists and there is no
`staging/assets/game.js`, these two references resolve differently:

```html
<!-- Wrong for this deployment layout -->
<script src="/assets/game.js"></script>
<!-- Relative to the exported page -->
<script src="./assets/game.js"></script>
```

**Observed synthetic HTTP check, 2026-11-28:** a Python loopback server
served a disposable export under `/export/`. Resolving the first reference
against `/export/index.html` and requesting it returned HTTP 404;
the relative reference returned HTTP 200 at `/export/assets/game.js`.
This exercised URL resolution and HTTP requests, not JavaScript or rendered
gameplay. The attempted headless Chromium run did not finish, so browser
execution remains unverified. itch.io documents the same subdirectory
hazard, but its CDN, HTTPS, embed behavior and response codes can differ
(official HTML5 guide re-read 2026-11-28).

From a full BeautifulRepo checkout, reproduce the synthetic HTTP comparison:

```sh
python -m unittest discover -s tests -p 'test_game_export_rehearsal.py' -v
```

The regression reads the two documented script references and checks both
server layouts: at the origin root both return the expected asset; under a
subdirectory the absolute reference returns 404 and the relative one returns
the expected bytes. It uses an ephemeral loopback port and disposable files,
not a browser or the hosted game. This test is part of the checkout test suite,
not a standalone skill installation requirement.

For an actual small export, the [Lantern Row browser starter](https://github.com/drevendev/BeautifulRepo/blob/master/examples/browser-game-starter/README.md)
adds an archive-to-HTTP regression: package the two reviewed source files,
serve their exact ZIP member bytes under `/export/`, and verify both the page
and relative script responses. Its optional Chromium smoke defaults to in-memory
DOM interaction; `--http-export` attempts the same interaction using real ZIP
member responses over loopback HTTP. HTTP browser execution remains unverified.
Neither check proves hosted playback.

Use the browser's network and console panels during your own authorized
first-play test. Check that script, image, audio and other required requests
succeed with the intended content, not merely an HTML fallback with HTTP 200.
Exercise one real player action and its visible result, restart and resize.
If saving is supported, verify refresh and persistence with disposable data.
A local HTTP check cannot reproduce the hosted iframe or its storage,
compression, security and mobile constraints.

### Keep one first-play evidence record per build

Copy this record into your own release checklist. Use `NOT RUN` when
evidence is missing rather than interpreting a successful preflight as a
successful game launch.

```text
Source commit:
Export artifact / SHA-256:
Date and tested browser / OS / device:
ZIP metadata preflight (exit and findings):
Local subdirectory launch (URL, action, result, failed requests):
Authorized hosted preview (build ID, launch mode, action, result):
Resize / fullscreen / input / audio:
Refresh / save / reset:
Untested scenarios and known failures:
Sanitized evidence location:
```

Keep the local and hosted outcomes separate. Redact private preview URLs,
tokens, local usernames and save data before sharing logs. Only record an
itch.io launch after observing the exact uploaded build in its actual embed;
neither this record nor the local server grants permission to upload.

## Verify browser saves before promising persistence

For a browser game using Web Storage, distinguish an in-session checkpoint,
a reload, a later browser session and an upgrade. A working launch is not
evidence of any of these. In the normal origin-based storage model,
`localStorage` is scoped to the scheme, host and port, not the URL path;
`sessionStorage` is also scoped to a tab. An iframe may have a different
origin from the visible store page, and browser privacy policies may restrict
or partition embedded storage. Private browsing may discard local state when
the private session ends. Do not promise that saves follow a player across
devices, origins or embed modes unless you have tested an actual migration
or synchronization mechanism.

### A disposable save-compatibility trial

This is a maintainer procedure. The offline `improve-readme` skill uses it
as writing guidance only; running game builds or accessing hosted previews
requires separate explicit authorization. Without supplied evidence, mark the
corresponding save behavior not verified.

Use a fresh browser profile and synthetic progress, never a player's real
save or account. With the maintainer's permission, test the exact old and
new builds in their intended launch contexts. For each row record the build
IDs, browser version, launch mode, observed result and any error. These are
test scenarios, **not observed results**:

| Scenario | What to verify |
| --- | --- |
| New game, then reload | Create a recognizable checkpoint; the expected progress returns or the game explicitly says it does not save. |
| Close and reopen the browser | Check the documented persistence policy in the same profile and launch context. |
| Old build to new build | Create progress using the old build, load the new build without clearing storage, and verify migration or an explicit incompatibility warning. |
| New build with storage unavailable | Check that the player gets an accurate warning or a documented no-save mode, rather than a false save confirmation. |
| Reset | Reset only the game's own save; confirm an unrelated synthetic storage key remains intact. |
| Hosted embed | Repeat the relevant checks in the actual authorized preview, including its launch mode; do not infer this outcome from a local origin. |

If there is no migration mechanism, state the expected reset behavior before
an update. Avoid blanket storage clearing: namespace save keys and version
the saved format, preserving unrelated application data. Test recovery from
an incompatible save separately from the happy path. Never ask a player to
paste private save contents or disable browser privacy protections to make
a test pass.

**Fictional comparison:** moving a test page from
`http://localhost:8000/v1/index.html` to
`http://localhost:8000/v2/index.html` leaves its origin unchanged; moving to
port 8001 changes it. This predicts a storage boundary, not the outcome of
a particular game's save migration. The hosted iframe may have additional
constraints.

A short reader-facing note could be: "Progress is stored locally in the
browser. Reload: verified on [build and browser]. Upgrade from [version]:
not verified. Other browsers, private browsing and hosted embed: not
verified." Replace each placeholder with actual evidence; the sample is
not a tested game claim.

Sources re-read **2026-12-02**: [MDN Web Storage API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Storage_API),
[MDN origin definition](https://developer.mozilla.org/en-US/docs/Glossary/Origin),
[MDN Storage Access API](https://developer.mozilla.org/en-US/docs/Web/API/Storage_Access_API)
and [itch.io HTML5 upload guide](https://itch.io/docs/creators/html5).
This is a manual verification recipe, not a browser or hosted-storage test.

## Screenshots, motion and store presentation

Use a real gameplay still before any large animation. Include descriptive
alt text and a written controls/result explanation. Avoid essential text
inside images, flashing autoplay, and audio-only instructions; caption or
transcribe video walkthroughs. Static source checks do not prove WCAG
conformance or a playable keyboard/controller route.

The [official itch.io creator guide](https://itch.io/docs/creators/getting-started)
recommends a 315:250 **cover aspect ratio** (for example 630×500) and
roughly 3–5 screenshots **for the itch.io page**. These are not GitHub
README image requirements. The [itch.io widget](https://itch.io/docs/creators/widget)
is intended for embedding on other websites; use a normal link in a GitHub
README rather than promising an embedded purchase or game iframe works.

## License code, art and audio explicitly

A public repository is not automatically open source. A code license
does not automatically give visitors permission to reuse game sprites,
music, sound effects, fonts, logos, trailers or third-party assets.
Identify exact file paths and the applicable rights for each category.
If an asset's terms are unknown, do not imply permission. Use the
[asset provenance guide](https://github.com/drevendev/BeautifulRepo/blob/master/guides/third-party-assets.md) and do not invent a
private security or takedown contact.

## Make updates and feedback actionable

Link real patch notes or devlogs for a verified playable build, including
save compatibility or reset behavior where tested. For bugs, request a
build ID, platform, short reproduction, expected/actual behavior and
sanitized evidence. Do not promise response times, security or accessibility
certification without the corresponding process and results.

Adapt the [game README template](../templates/GAME_README.template.md) and
use the [first-success checklist](../checklists/first-success.md).
The [application guide](https://github.com/drevendev/BeautifulRepo/blob/master/guides/application-repositories.md) has more detail on
services and data handling; this guide focuses on games' mixed audience.

## Sources and boundaries

Reviewed **2026-11-14**:

- [GitHub — About READMEs](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes)
  — first-use information and navigation.
- [GitHub — Licensing a repository](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository)
  — public availability is not a reuse license.
- [itch.io — Your first page](https://itch.io/docs/creators/getting-started)
  — page presentation, cover and screenshot guidance.
- [itch.io — Embeddable widget](https://itch.io/docs/creators/widget)
  — embedding on external sites.

The accompanying Lantern Row example is a tested **source-only terminal
puzzle**, not a hosted game, released download, license opinion, accessibility
certification or real-player evaluation.
