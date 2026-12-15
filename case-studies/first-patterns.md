# First pattern studies

The first three studies were observed on **2026-10-03**. These are bounded source
inspections, except for explicitly described local experiments. They are not
rankings by popularity, visual certifications or endorsements of every upstream claim.
Blob identifiers record the inspected file contents; upstream default-branch links may move.
No upstream artwork, source code or substantial prose is copied into this collection.

## Devostasis: make the result inspectable

Source: [README](https://github.com/drevendev/devostasis/blob/master/README.md),
blob `d20eb2ba4b9ada56d5c7d9d67a1cc8048668eb96`; full README inspected.

**Observed:** a specific product promise, named dimensions, an inline text report,
an output-artifact table and explicit treatment of missing evidence.

**Adopt:** show a representative result and explain its limits. BeautifulRepo's checklist
uses separate findings rather than a single aesthetic or health score; the catalog tool
states exactly what it validates.

**How:** place the result before exhaustive reference material; distinguish “not checked”
from “missing”. **Defer:** a live Devostasis integration until installation, configuration
and output have actually been tested. Do not infer implementation behavior from its README.

## Hungry Crab: give research a recognizable workflow

Source: [README](https://github.com/drevendev/HungryCrab/blob/master/README.md),
blob `0753c334b6f39177224a1eac29cdbcad4d28ca87`; partial inspection of introduction,
terminology, installation, command walkthrough, configuration and miner descriptions.
The remaining README is not covered by this study.

**Observed:** a distinctive identity, a glossary, step-by-step commands and evidence-linked
transfer decisions. **Adopt:** every resource should say what it solves and how to use the
idea locally. Explain metaphors instead of expecting newcomers to know them.

**How:** attach a decision and caveat to each catalog card. **Defer:** automated ingestion,
license conclusions and issue serving until separately evaluated. A memorable identity is
inspiration, not permission to copy a mascot or execute a foreign repository.

## Gum: connect a demo to its source

Source: [README](https://github.com/charmbracelet/gum/blob/main/README.md),
blob `ed90af80689fc2e24bf08179f96613e390766838`; lines 1–130 inspected.

**Observed:** a demo linked to a script, a short tutorial, and installation alternatives
with less-common paths collapsed under details. **Adopt:** let readers move from result
to example source, and use progressive disclosure for secondary paths.

**How:** show one useful example before presenting the full option space. **Defer:** copying
media or assuming animated previews are accessible. These observations are based on README
source; visual rendering and assistive-technology behavior have not been tested.

## ripgrep: show what a clean result excludes

Observed on **2026-12-15**. The public [ripgrep 14.1.1 release notes](https://github.com/BurntSushi/ripgrep/releases/tag/14.1.1)
identify the default search exclusions and link to [commit `4649aa9700619f94cf9c66876e9549d83420e16c`](https://github.com/BurntSushi/ripgrep/commit/4649aa9700619f94cf9c66876e9549d83420e16c).
This is a historical version, not a recommendation to install that version.
The pinned README and guide could not be retrieved through the anonymous web
reader; the release note and commit page were accessible. No upstream source
code, screenshot or benchmark is reproduced.

**Observed pattern:** describe what is excluded alongside what the tool does.
A search result is meaningful only within its search coverage. The same applies
to an audit report: a clear result is not proof that all files were checked.

### Reproduce a coverage difference on synthetic files

Optional experiment: Python 3.11+ and a trusted, already installed `rg` on
`PATH` (check `rg --version`). Save the following as `coverage_demo.py` in a
trusted directory and run `python coverage_demo.py`. It creates a disposable
directory, searches only invented markers, checks both streams and exit codes,
and verifies that the fixture bytes remain unchanged. No download, installation,
real repository or configuration file is needed; ripgrep is **not** a
BeautifulRepo dependency. The temporary directory is removed on exit.

```python
import subprocess
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    files = {
        ".ignore": "ignored.txt\n",
        "visible.txt": "DEMO_MARKER\n",
        "ignored.txt": "DEMO_MARKER\n",
        ".hidden.txt": "DEMO_MARKER\nHIDDEN_ONLY\n",
    }
    for name, content in files.items():
        (root / name).write_bytes(content.encode("utf-8"))
    before = {p.name: p.read_bytes() for p in root.iterdir()}

    cases = [
        ([], "DEMO_MARKER", 0, ["visible.txt"]),
        (["--hidden"], "DEMO_MARKER", 0, [".hidden.txt", "visible.txt"]),
        (["--no-ignore"], "DEMO_MARKER", 0, ["ignored.txt", "visible.txt"]),
        (["--hidden", "--no-ignore"], "DEMO_MARKER", 0,
         [".hidden.txt", "ignored.txt", "visible.txt"]),
        ([], "HIDDEN_ONLY", 1, []),
        (["--hidden"], "HIDDEN_ONLY", 0, [".hidden.txt"]),
    ]
    for flags, query, expected_exit, expected_files in cases:
        result = subprocess.run(
            ["rg", "--no-config", "--color", "never", "--files-with-matches",
             "--sort", "path", *flags, query, "."],
            cwd=root, capture_output=True, text=True, timeout=10,
        )
        paths = [line.replace("\\", "/").removeprefix("./")
                 for line in result.stdout.splitlines()]
        if (result.returncode, paths, result.stderr) != (
            expected_exit, expected_files, ""
        ):
            raise SystemExit(f"Unexpected result: {flags}, {query}")
        print(f"exit={result.returncode} {flags} {query}: {paths}")
    if before != {p.name: p.read_bytes() for p in root.iterdir()}:
        raise SystemExit("Fixture changed")
    print("Fixture unchanged")
```

**Observed** with the existing ripgrep 14.1.1 and Python 3.13.5 on Linux:
all six expected command results matched and the fixture was unchanged.

| Search scope | Marker | Files found | Exit |
| --- | --- | --- | --- |
| Default | `DEMO_MARKER` | `visible.txt` | 0 |
| Include hidden | `DEMO_MARKER` | `.hidden.txt`, `visible.txt` | 0 |
| Disable ignore filtering | `DEMO_MARKER` | `ignored.txt`, `visible.txt` | 0 |
| Both flags | `DEMO_MARKER` | all three marked files | 0 |
| Default | `HIDDEN_ONLY` | none | 1 |
| Include hidden | `HIDDEN_ONLY` | `.hidden.txt` | 0 |

The last two rows show why even an empty result needs a scope statement.
Do not generalize this small fixture to binary files, symlinks, every ignore
configuration or all platforms; Windows and macOS were not tested. No source
build, installation verification, or upstream change was performed. Do not
turn on broader search for confidential or arbitrary real directories just
to reproduce this result.

**Adopt:** in an audit or scanner README, name the inspected locations,
the default exclusions and the interpretation of a clear result next to
the first command. Keep wider coverage a deliberate, documented choice.
For example, an accurate BeautifulRepo entry-point coverage statement is:

> The local audit checks selected entry-point documents in `.github`, the
> root and `docs`, not every nested document. A result without findings
> does not establish that the remaining repository is clear.

The [entry-point audit scope](../guides/repository-audit.md#scope-and-reading-boundaries)
describes the actual selection and reading rules. The separate link checkers
have different coverage; do not imply that changing a search flag expands
BeautifulRepo's own audit scope. This is a documentation pattern and a
tested synthetic comparison, not a complete coverage or security certificate.


## GitHub README precedence: improve the page the visitor actually receives

Observed in [GitHub's README documentation](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes)
on **2026-12-15**: the platform prefers a README in `.github`, then one in
the repository root, then one in `docs`. An improved root README may therefore
leave the repository's visitor-facing introduction unchanged.

**Reproduce on a disposable synthetic checkout.** In a new empty directory
with Git and a POSIX shell, run the following. The files are invented, not
copied from another project. Do not run these mutation commands in an existing
repository.

~~~bash
(
set -eu
git init -q
git config user.name 'Synthetic example'
git config user.email 'example@example.invalid'
mkdir -p .github docs
printf '# Old front page\n' > .github/README.md
printf '# Root draft\n' > README.md
printf '# Documentation index\n' > docs/README.md
git add .github/README.md README.md docs/README.md
git commit -qm 'Synthetic starting files'
before=$(git rev-parse HEAD)

printf '# Improved root README\n' > README.md
git add README.md
git commit -qm 'Improve root README'
after=$(git rev-parse HEAD)

git ls-tree -r --full-tree --name-only "$after" -- .github/README.md README.md docs/README.md
git diff --name-only "$before" "$after"
test "$(git rev-parse "$before:.github/README.md")" = "$(git rev-parse "$after:.github/README.md")"
test "$(git rev-parse "$before:README.md")" != "$(git rev-parse "$after:README.md")"
printf 'Both blob comparisons passed.\n'
)
~~~

**Observed locally:** Git 2.47.3 on Linux listed all three paths; the diff
listed only `README.md`. Both blob comparisons succeeded. The root
introduction changed while the higher-priority file remained byte-identical.
Retiring the obsolete `.github/README.md` in a third synthetic commit
left only the root and documentation README paths in the tree. No GitHub
repository was created or rendered for this experiment.

**Adopt:** before reviewing a front-page redesign, inventory the candidate
README files at the proposed revision, identify the intended entry point, and
review the file that the hosting service selects. In an actual project, first
check why each README exists; update the intended entry point or retire an
obsolete duplicate through an ordinary reviewed change. Do not delete files
just because more than one exists. Recheck the rendered repository landing page
after integration.

BeautifulRepo's [entry-point audit](../guides/repository-audit.md#scope-and-reading-boundaries)
can also report its selected README in the JSON `documents.readme` field.
That is an offline heuristic, not a hosting-service preview. The exact-path
Git example above inventories only the three spelled `README.md` names;
inspect alternate names and formats separately. The experiment establishes
committed source identity, not rendered GitHub behavior, an accessibility
result, or Windows/macOS compatibility.

## Selection rule for future studies

Choose varied project types, not just large star counts. Each study must name its source,
inspection scope, reusable pattern, local action, tradeoff and verification status.
Negative examples should describe a reproducible obstacle without disparaging maintainers.
