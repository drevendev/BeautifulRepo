# Case studies

Real applications of the handbook to real repositories. Each case follows the same
procedure, so cases can be compared, and every claim can be traced to a revision, a
command or an observation. An **in-progress** case documents which parts of that
procedure have not been executed; a source comparison alone is not a finished case.

| Case | Repository | Status |
| --- | --- | --- |
| [README before/after](readme-first-success-case.md) | BeautifulRepo | complete; written before this procedure, which it shaped |
| [Offline first success](patchpitch.md) | PatchPitch | complete; change merged as PatchPitch#90 |
| [Milestone-claim drift](trade_simulation.md) | trade_simulation | in progress; pinned and live 320 px and native 400% browser observations, broader accessibility/deployment proof pending |
| [First-run and reporting-route case](quillgrain.md) | Quillgrain + Quillgrain_Voice_Common | in progress; [evidence map](quillgrain.md#evidence-map) for pinned source and historical upstream CLI/pack CI output, no target intervention or independent fresh-clone run |
| [HungryCrab first command](hungrycrab-first-command.md) | HungryCrab (public) | source-only; pinned evidence and proposed first-screen copy, no target change or runtime test |
| [One local verification command](checkout-verification.md) | BeautifulRepo | merged source + CI evidence, first-use observation incomplete |
| [First pattern studies](first-patterns.md) | Devostasis, Hungry Crab, Gum, ripgrep, GitHub README precedence | source observations and synthetic search-coverage and front-page selection comparisons; no upstream changes |

## Source-only reviews: useful, but not a before/after

A **source-only** study can help a reader when no upstream patch or actual
first-run test exists. Use the [anonymous public-source verification recipe](../guides/public-source-verification.md)
for a copyable no-credential preflight, then the [source-only case template](../templates/SOURCE_ONLY_CASE.template.md)
to record an editorial proposal without claiming a completed intervention.
The [HungryCrab study](hungrycrab-first-command.md) demonstrates this evidence class.

**Check public reproducibility first:** inspect the exact target commit and
source-file permalinks without a privileged account, record the method and
date, and confirm an independent visitor can see them. Being able to fetch
a private repository with an authenticated connector does **not** make it a
public case study. A 404 is *inconclusive* (private, deleted, incorrect path,
permissions, rate limiting or transient errors). If public evidence cannot
be confirmed, **defer** rather than publish privileged source details. A
fictional example may be created independently, but must not leak private facts.

Use full commit SHAs for inspected files; separately date visibility, releases,
security settings and other metadata that Git does not freeze. Mark commands,
rendering, target changes and external-host checks **NOT RUN / NONE** when absent.
Even public, unlicensed source is not permission to reproduce its code or
images; see [rights and quoting](#rights-and-quoting).

This procedure is an editorial reproducibility gate, not a guarantee of
usability or public availability forever. Reference: [GitHub's README
guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes)
and [Open Source Guides' starting-a-project checklist](https://opensource.guide/starting-a-project/),
reviewed **2026-11-18**.

## The procedure

A case changes the target through that repository's normal pull request. It never edits
another repository without its owner's permission. The steps below are the minimum.

### 1. Snapshot "before"

- The full commit SHA and the date of observation.
- Repository metadata from `gh api repos/OWNER/REPO`: description, topics,
  homepage and licence. Record the observation date separately: provider
  metadata is **not pinned** by a Git commit.
- Releases and tags (`gh release list`, `git tag`), distinguishing a Git
  tag from an actual published GitHub Release.
- The pinned tree's `SECURITY.md`, if any, and its actual reporting
  instructions. A security policy does **not** establish that GitHub's
  separate private-vulnerability-reporting feature is enabled.
- For a dated, read-only check of that GitHub feature on a public repository,
  use the documented `GET` endpoint with a GitHub CLI session. The `-i`
  option prints the HTTP status line as well as the JSON response:

  ```sh
  gh api -i -H 'Accept: application/vnd.github+json' repos/OWNER/REPO/private-vulnerability-reporting
  ```

  Only an observed HTTP 200 response containing a boolean `enabled` value
  supports recording **enabled** or **disabled**, and only as of that check.
  Record the date and endpoint alongside the result. Authentication, API,
  network or access failures are **unknown**, not evidence of disabled
  reporting. Don't print tokens, probe with `PUT`/`DELETE`, invent an email
  address, or file a sensitive vulnerability in a public issue. A missing
  tracked policy also does not rule out an inherited security policy.
  See [GitHub's REST endpoint](https://docs.github.com/en/rest/repos/repos#check-if-private-vulnerability-reporting-is-enabled-for-a-repository),
  [private-reporting guidance](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/report-privately)
  and [GitHub CLI `--include` reference](https://cli.github.com/manual/gh_api)
  (all reviewed 2026-11-08).

### 2. Audit with pinned tools

Run BeautifulRepo's tools from a **pinned**, reviewed commit, never from a moving
branch, in isolated mode and with an explicit root. Use the same clean auditor
checkout, Python version and explicit audit profile for both target snapshots.
Record the full Git SHA of each target and the auditor, the interpreter version,
OS and observation date. A SHA alone does not establish a clean checkout.

### Preflight: look for local entries before collecting evidence

A committed revision does not account for generated files or ignored local
fixtures that the offline checkers may read. For example, an ignored demo
directory can make a broken reader route appear to work. A default
`git status --porcelain` can report nothing in that situation.

In a trusted, ordinary disposable checkout (not an untrusted repository or
Git configuration), run this POSIX shell function before either audit.
Replace the example paths and expected full commit IDs. Check the auditor
checkout as well as both target snapshots, before running tools that might
generate local files.

~~~bash
check_snapshot() (
  snapshot=$1
  expected=$2
  export GIT_NO_REPLACE_OBJECTS=1
  inside=$(git -C "$snapshot" rev-parse --is-inside-work-tree) || exit 2
  prefix=$(git -C "$snapshot" rev-parse --show-prefix) || exit 2
  actual=$(git -C "$snapshot" rev-parse --verify HEAD) || exit 2
  if [ "$inside" != true ] || [ -n "$prefix" ] || [ "$actual" != "$expected" ]; then
    printf '%s\n' 'INCONCLUSIVE: wrong checkout root or revision.' >&2
    exit 2
  fi
  index=$(git --no-optional-locks -C "$snapshot" ls-files -v) || exit 2
  if printf '%s\n' "$index" | LC_ALL=C grep -q '^[a-zS] '; then
    printf '%s\n' 'REVIEW: Git reports assume-unchanged or skip-worktree entries.'
    exit 1
  else
    [ "$?" -eq 1 ] || exit 2
  fi
  state=$(git --no-optional-locks -C "$snapshot" status --porcelain=v1 \
    --untracked-files=all --ignored=matching --ignore-submodules=none) || exit 2
  if [ -n "$state" ]; then
    printf '%s\n' 'REVIEW: Git reports local entries.'
    exit 1
  fi
  printf '%s\n' 'CLEAR: Git reports no local entries.'
)

check_snapshot '/absolute/path/to/target-snapshot' 'EXPECTED_FULL_COMMIT_SHA'
~~~

Exit 0 means Git reported no local entries or screened index flags at the
expected checkout root and revision; exit 1 means inspect the local entries
or flags privately, and exit 2 means the preflight could not establish the
requested comparison. Do not
continue after 1 or 2 as if the snapshot were clean. Prefer a new disposable
checkout over deleting or resetting a user's local files. The function does
not print the status listing; Git errors on stderr may still contain paths.
`--no-optional-locks` avoids the optional index refresh performed by status.
See [Git status](https://git-scm.com/docs/git-status) (reviewed 2026-12-14)
and [Git ls-files](https://git-scm.com/docs/git-ls-files) (reviewed 2026-12-21).
The index screen uses `-v`: lowercase status tags indicate assume-unchanged,
and `S` or `s` indicates skip-worktree. The shell variant uses Git's default
quoted filename output (not `-z`), so embedded newlines do not become extra
status records. Neither variant prints the index listing.

A synthetic Git 2.47.3 trial observed a clear status with the committed
fixture alone, a default status with no output after adding an ignored
`cache/hidden.txt`, and exit 1 from this preflight for that same checkout.
Separate trials detected an untracked file, an unstaged edit and a staged
edit; an incorrect revision, nested directory or nonrepository returned 2.
Removing the synthetic changes restored exit 0.

This is a screening check, not a byte-for-byte inventory, a sandbox or proof
of a complete checkout. The index screen detects reported skip-worktree and assume-unchanged flags,
but does not establish that sparse checkout is disabled, that all bytes match
Git objects, or that submodules are complete. Checkout filters, ignored
contents inside submodules, missing submodule material and concurrent edits
can limit what Git reports. Do not use sparse checkout or manual index flags
for this simple comparison; verify required
submodules, LFS objects and other setup separately. Git can use configured
filters or helpers; run it only in a reviewed local Git environment. This
does not run a target's demo or establish first-user success.

#### A clean sparse checkout can hide the actual entry point

A concrete reason to require a full checkout: Git's [sparse-checkout command](https://git-scm.com/docs/git-sparse-checkout)
can omit tracked files without reporting them as deletions. GitHub's
[README precedence](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes)
prefers a README in `.github` over the root README (both sources reviewed
2026-12-15). A sparse worktree can therefore hide the higher-priority
introduction even when the status command alone reports no local entries.
The updated preflight also screens the index flags.

Reproduce this with Git and a POSIX shell in a **new empty disposable
directory** only. The sparse-checkout commands change the working tree;
never apply this experiment to an existing project or a user's checkout.

~~~bash
(
  set -eu
  git init -q
  git config user.name 'Synthetic example'
  git config user.email 'example@example.invalid'
  mkdir -p .github src
  printf '# Visitor-facing README\n' > .github/README.md
  printf '# Root fallback\n' > README.md
  printf 'Synthetic source\n' > src/example.txt
  git add .github/README.md README.md src/example.txt
  git commit -qm 'Synthetic repository'
  revision=$(git rev-parse HEAD)
  status() {
    git --no-optional-locks status --porcelain=v1 \
      --untracked-files=all --ignored=matching --ignore-submodules=none
  }

  test -f .github/README.md && test -z "$(status)" || exit 1
  git sparse-checkout set --cone src
  test ! -e .github/README.md && test -f README.md || exit 1
  test -z "$(status)" && test "$(git rev-parse HEAD)" = "$revision" || exit 1
  test "$(git ls-tree -r --name-only HEAD -- .github/README.md)" = .github/README.md

  git sparse-checkout disable
  test -f .github/README.md && test "$(git rev-parse HEAD)" = "$revision" || exit 1
  test -z "$(status)"
  printf 'Sparse-checkout comparison passed.\n'
)
~~~

**Observed on Linux with Git 2.47.3:** all five stages matched expectations.
The initial checkout contained both README files. The sparse checkout omitted
`.github/README.md`, retained `README.md`, and reported no local entries
at the same HEAD. The committed tree still contained both files. Disabling
sparse checkout restored the omitted file without changing HEAD or status.

**Apply this before a real audit:** when a reader-facing file appears missing,
compare the working-tree inventory with the pinned Git tree. Check whether
sparse checkout is active (for example with `git sparse-checkout list` in
a trusted checkout). If active, use a separate full disposable checkout for
the audit instead of changing the user's existing working tree. Verify required
submodules, LFS objects and other setup separately. Do not invent a missing-file
fix when the actual problem is incomplete local coverage.

This experiment tested Git only, not the BeautifulRepo audit executable or
hosted GitHub rendering. Windows, macOS, manual index flags and partial-clone
object availability were not tested. See the [front-page selection pattern](first-patterns.md#github-readme-precedence-improve-the-page-the-visitor-actually-receives)
for the related committed-file comparison.

#### Portable snapshot preflight (no POSIX shell required)

If you use the portable capture procedure below, you can also screen the
auditor and each target snapshot without Bash. Save this Python 3.11+ script
as `check_snapshot.py` in a trusted directory outside the checkouts. Use a
trusted Git executable on `PATH` and a normal local Git environment; do not
run it against untrusted Git configuration. Supply an absolute checkout root
and the expected full commit ID (replace the placeholder):

```powershell
python -I "C:\private\check_snapshot.py" "C:\snapshots\target" EXPECTED_FULL_COMMIT_SHA
$LASTEXITCODE
```

In PowerShell, inspect `$LASTEXITCODE` immediately after each invocation.
On POSIX, the same Python script accepts absolute POSIX paths and the shell
exit status. Stop if any required snapshot returns a nonzero result.

```python
import os
import subprocess
import sys
from pathlib import Path


def main():
    if len(sys.argv) != 3 or not Path(sys.argv[1]).is_absolute():
        print('INCONCLUSIVE: supply an absolute checkout path and full SHA.')
        return 2
    root, expected = sys.argv[1:]
    env = dict(os.environ, GIT_NO_REPLACE_OBJECTS='1')

    def git(*args):
        return subprocess.run(
            ['git', '--no-optional-locks', '-C', root, *args],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            check=True, timeout=30,
        ).stdout

    try:
        inside = git('rev-parse', '--is-inside-work-tree').strip()
        prefix = git('rev-parse', '--show-prefix').rstrip(b'\r\n')
        actual = git('rev-parse', '--verify', 'HEAD').strip().decode('ascii')
        if inside != b'true' or prefix or actual != expected:
            print('INCONCLUSIVE: wrong checkout root or revision.')
            return 2
        index = git('ls-files', '-v', '-z')
        if any(entry[:1] == b'S' or entry[:1].islower() for entry in index.split(b'\0')):
            print('REVIEW: Git reports assume-unchanged or skip-worktree entries.')
            return 1
        state = git('status', '--porcelain=v1', '--untracked-files=all',
                    '--ignored=matching', '--ignore-submodules=none')
    except (OSError, subprocess.SubprocessError, UnicodeError):
        print('INCONCLUSIVE: Git inspection failed.')
        return 2
    if state:
        print('REVIEW: Git reports local entries.')
        return 1
    print('CLEAR: Git reports no local entries.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
```

The exit meanings and checkout limitations are the same as for the shell
preflight. This version additionally returns 2 for a missing Git executable,
a failed Git command or a 30-second per-command timeout. It deliberately
does not print Git stderr or filenames from status; investigate failures
privately. The script does not reset or clean a checkout. It is not a
sandbox, a continuous write monitor or a byte-level comparison.

On 2026-12-14, a synthetic Linux trial using Python 3.13.5 and Git 2.47.3
checked 11 scenarios: clean, ignored, untracked, unstaged, staged, wrong SHA,
nested path, nonrepository, relative path, missing Git and restored clean
state. The fixture path included spaces and a non-ASCII character. All
expected exits matched, and no fixture paths or status filenames appeared in
the captured diagnostics. The PowerShell invocation and Windows behavior
have **not** been executed; portability here describes the implementation,
not an observed Windows PASS.

**Index-flag screening trial, 2026-12-21 (Linux, Git 2.47.3,
Python 3.13.5):** both updated preflight variants returned the expected
status in six synthetic scenarios:

| Disposable checkout state | Status alone | Both preflights |
| --- | --- | --- |
| Clean, including a tracked filename containing a newline | clean | 0 |
| Edited README marked assume-unchanged | clean | 1 |
| Same edit after clearing the flag | dirty | 1 |
| Missing README marked skip-worktree | clean | 1 |
| Restored file and cleared flag | clean | 0 |
| Both index flags on the same restored file | clean | 1 |

The fixture path contained spaces; neither variant printed the checkout
path or README filename. This trial deliberately changed flags only in a
disposable synthetic repository, not a real target. Do not clear flags or
restore files in an existing user checkout to force a CLEAR result; use a
separate full snapshot. The check is an additional screen, not proof of
byte equality, recursive submodule coverage, or browser behavior. Windows
and macOS were not exercised in this trial. See
[Git update-index](https://git-scm.com/docs/git-update-index) for the
distinction between the two flags (reviewed 2026-12-21).

#### A clean parent checkout can still lack a submodule's documentation

When a demo or documentation route crosses a Git submodule boundary, screen
the submodule checkout separately. From each trusted, disposable snapshot
(including the auditor if it uses submodules), run:

```sh
git --no-optional-locks submodule status --recursive
```

Check the command's exit status **and** the first character of each output
record. A successful command can still report incomplete coverage.

| Prefix | Interpretation | Decision |
| --- | --- | --- |
| `-` | Submodule is not initialized. | Coverage incomplete; do not report the missing files as a confirmed broken reader route. |
| `+` | Checked-out commit differs from the containing index. | Comparison is not pinned to the intended snapshot. |
| `U` | Merge conflict. | Stop the comparison. |
| Space | Reported commit matches the containing index. | Continue checking the required files and local changes; this is not a clean-tree result. |

A nonzero exit is inconclusive. An empty successful listing means no
submodules were reported, not that every required dependency is present.
Review the recorded gitlinks and required paths if a route depends on them.
Do not use the `--cached` option for this working-tree check.

**Observed synthetic trial, 2026-12-28 (Linux, Git 2.47.3):** a local parent
repository recorded a child repository under `examples/demo`. The child
contained a README and two commits. A fresh parent clone without recursive
initialization produced the following results at the same parent HEAD:

| Child checkout | Parent porcelain status | Recursive status prefix | README present |
| --- | --- | --- | --- |
| Uninitialized | Empty | Minus | No |
| At recorded commit | Empty | Space | Yes |
| At another commit | Nonempty | Plus | Yes |
| At recorded commit, README edited | Nonempty | Space | Yes |

This explains why the earlier local-entry screen is necessary but not
sufficient for a complete reader-route audit. The trial used only local
synthetic repositories, no network or target code. Nested submodules,
conflicted entries, Windows/macOS, LFS, and actual checker or browser
behavior were not tested.

For a real incomplete checkout, inspect the pinned `.gitmodules` and
the dependency's provenance before separately authorizing any fetch or
initialization. Prefer a new disposable snapshot; do not automatically
update or reset a user's submodules. Keep the output private if paths are
sensitive. A matching prefix does not verify ignored files, filtered bytes,
nested worktree cleanliness, or the availability of a published demo.

Source: [Git submodule status](https://git-scm.com/docs/git-submodule)
(reviewed 2026-12-28).

#### A clean checkout can still fail a documented direct invocation

The committed mode and local execution permission are separate evidence.
Git's [core.fileMode setting](https://git-scm.com/docs/git-config/2.47.0#Documentation/git-config.txt-corefileMode)
(reviewed 2026-12-29) can make status ignore executable-bit differences.
A README that promises `./demo.sh` can therefore fail on a checkout that
passes the status and revision screens above, even if the script was
correctly committed as executable.

For a reviewed direct POSIX entry point, inspect these three signals from
the trusted checkout root (replace the literal script name):

~~~sh
git ls-tree HEAD -- demo.sh
git --no-optional-locks -c core.filemode=true status --porcelain=v1 -- demo.sh
test -x demo.sh
~~~

Require a committed `100755 blob` entry for an ordinary script, no
unexpected status entry, and an executable local file. Check each command's
status separately; an empty tree result is not success evidence. The
per-command override does not persist a configuration change; on filesystems
that cannot represent POSIX modes, treat a discrepancy as a platform
limitation to investigate rather than changing the user's configuration.

**Observed in a disposable synthetic repository on Linux, Git 2.47.3 and
Bash 5.2.37 (2026-12-29):** a committed executable script printed `three`.
After setting only that test repository's `core.filemode=false` and removing
the execute bits, HEAD and its `100755` tree entry were unchanged, ordinary
status was empty, and direct invocation returned 126. The one-command
override reported ` M demo.sh` without changing the configured value.
`sh demo.sh` still printed `three`; restoring the bits restored direct
execution and clear status.

Do not substitute interpreter execution for an advertised direct invocation
in a success receipt. Inspect the distribution and run the actual documented
command only after reviewing and authorizing its execution in a disposable
environment. See the [executable-entry recipe](../guides/maintenance-workflow.md#verify-executable-entry-points-in-a-fresh-checkout)
for the converse error (a locally executable script committed as
non-executable). Neither test proves Windows, archive, shebang or mount
compatibility, nor the behavior of another project's script.

#### A clean checkout can still contain a symbolic-link placeholder

A path can exist at the expected revision but contain different reader-facing
content. With Git's [core.symlinks setting](https://git-scm.com/docs/git-config/2.47.0#Documentation/git-config.txt-coresymlinks)
(reviewed 2027-01-01) disabled, Git may materialize a committed symbolic link as
a regular file containing the link target's name. Clean status and a successful
existence check cannot distinguish these two cases.

For a documented local route that is intended to be a symbolic link, inspect
the committed type and local type separately in a trusted POSIX checkout
(replace the literal example path):

~~~sh
git ls-tree HEAD -- DEMO.md
test -L DEMO.md
git config --type=bool --get core.symlinks
~~~

A committed `120000 blob` entry describes a symbolic link. Exit 0 from
`test -L` confirms the local path is a symbolic link, but does not confirm
that its target exists or stays inside the checkout. The configuration
query is context: an unset key is not evidence that links are disabled.
An empty tree result or a failed Git command is inconclusive, not a pass.
Do not dereference an unreviewed link; inspect its committed destination and
verify the intended in-checkout route before opening it.

Reproduce the difference in a **new empty disposable directory** on a
POSIX filesystem supporting symbolic links. This creates only synthetic
repositories and requires no network:

~~~sh
(
  set -eu
  git init -q source
  git -C source config user.name 'Synthetic example'
  git -C source config user.email example@example.invalid
  mkdir source/docs
  printf '# Demo instructions\n' > source/docs/demo.md
  ln -s docs/demo.md source/DEMO.md
  git -C source add docs/demo.md DEMO.md
  git -C source commit -qm fixture
  git clone -q -c core.symlinks=true source linked
  git clone -q -c core.symlinks=false source plain

  test "$(git -C linked rev-parse HEAD)" = "$(git -C plain rev-parse HEAD)"
  for d in linked plain; do
    tree=$(git -C "$d" ls-tree HEAD -- DEMO.md)
    case "$tree" in
      '120000 blob '*) ;;
      *) exit 1 ;;
    esac
    status=$(git -C "$d" status --porcelain=v1 --untracked-files=all --ignored=matching)
    test -z "$status"
  done
  test -L linked/DEMO.md
  test ! -L plain/DEMO.md
  test -f plain/DEMO.md
  test "$(cat linked/DEMO.md)" = '# Demo instructions'
  test "$(cat plain/DEMO.md)" = 'docs/demo.md'
  printf 'Symbolic-link checkout comparison passed.\n'
)
~~~

**Observed 2027-01-01 (Linux, Git 2.47.3):** both local clones had the same
HEAD, an identical `120000 blob` tree entry and empty porcelain status.
Reading the symbolic link returned the synthetic heading; reading the regular
placeholder returned only `docs/demo.md`.

For a portable first-success route, prefer a direct Markdown link to the
actual tracked document, or explicitly document any symbolic-link requirement.
If an intended symbolic link is missing in a particular checkout, report a
local materialization limitation before proposing a repository content fix.
Do not change a user's Git configuration or recreate their links to obtain a
passing observation. This trial did not test Windows, GitHub rendering,
broken or escaping links, archives, or the BeautifulRepo checkers themselves.

### Capture the audit results

For a POSIX shell, run this from the trusted auditor checkout. Replace both
paths and the audit audience: the target must be an already prepared snapshot, and the evidence directory
must be new, outside both checkouts, with an existing trusted private parent.
Repeat for the after snapshot with a different evidence directory.

```bash
target='/absolute/path/to/target-snapshot'
evidence='/absolute/path/to/new-case-evidence'
profile='public'
(
  set -eu
  case "$profile" in
    public|private|internal) ;;
    *) printf '%s\n' 'Choose public, private or internal.' >&2; exit 2 ;;
  esac
  python -I - "$target" "$evidence" <<'PYTHON'
import sys
from pathlib import Path

auditor = Path.cwd().resolve()
target, evidence = map(Path, sys.argv[1:])
if not target.is_absolute() or not evidence.is_absolute():
    raise SystemExit("use absolute target and evidence paths")
target, evidence = target.resolve(), evidence.resolve()
if not target.is_dir() or not evidence.parent.is_dir():
    raise SystemExit("target and trusted evidence parent must exist")
if any(evidence.is_relative_to(root) for root in (auditor, target)):
    raise SystemExit("evidence must be outside both checkouts")
PYTHON
  umask 077
  mkdir "$evidence"
  capture() {
    name=$1; shift
    status=0
    "$@" > "$evidence/$name.out" 2> "$evidence/$name.err" || status=$?
    printf '%s\n' "$status" > "$evidence/$name.status"
  }
  capture audit python -I tools/repo_audit.py "$target" --profile "$profile" --format json --fail-on never
  capture markdown python -I tools/docs_links.py --root "$target"
  capture html python -I tools/html_navigation.py --root "$target"
)
```

Set `profile` to `private` or `internal` for those audiences; the example
uses `public`. An invalid profile stops before creating evidence or running
any checker. The Python 3.11+ preflight also rejects relative paths, a missing
snapshot or evidence parent, and a resolved evidence path inside either checkout
before creating the directory. Use stable trusted paths; this is a setup check,
not a sandbox or protection against concurrent filesystem changes. The link-check commands and their failure behavior are unchanged.
Do not publish evidence from non-public targets. The capture block continues after a nonzero checker exit so all three
independent results can be inspected. Its own success means only that the capture
steps completed, **not** that the checks passed. Inspect every status, stdout and
stderr file; a missing, incomplete or invalid report, launch failure or unexpected
diagnostic is not clean evidence. Never replace a failed output with an empty
report or treat `--fail-on never` as a passing audit. Keep raw reports private and
review the [confidentiality checklist](../checklists/confidentiality.md) before
publishing excerpts.

#### Portable capture (Windows or POSIX)

If a POSIX shell is unavailable, save the following Python 3.11+ block as
`capture_case.py` in a trusted private directory **outside both checkouts**.
Run it from the pinned auditor checkout with the same trusted Python interpreter
used for the audit. Pass two absolute paths (quote paths with spaces) and
the explicit audience (`public`, `private` or `internal`):

```powershell
python -I "C:\private\capture_case.py" "C:\snapshots\target" "C:\private\case-before" public
```

```python
import subprocess
import sys
from pathlib import Path

if len(sys.argv) != 4:
    raise SystemExit("usage: capture_case.py TARGET NEW_EVIDENCE_DIR PROFILE")
profile = sys.argv[3]
if profile not in ("public", "private", "internal"):
    print("Choose public, private or internal.", file=sys.stderr)
    raise SystemExit(2)
auditor = Path.cwd().resolve()
target, evidence = map(Path, sys.argv[1:3])
if not target.is_absolute() or not evidence.is_absolute():
    raise SystemExit("use absolute target and evidence paths")
target, evidence = target.resolve(), evidence.resolve()
if not target.is_dir() or not evidence.parent.is_dir():
    raise SystemExit("target and trusted evidence parent must exist")
if any(evidence.is_relative_to(root) for root in (auditor, target)):
    raise SystemExit("evidence must be outside both checkouts")

checks = (
    ("audit", "repo_audit.py", [str(target), "--profile", profile,
                             "--format", "json", "--fail-on", "never"]),
    ("markdown", "docs_links.py", ["--root", str(target)]),
    ("html", "html_navigation.py", ["--root", str(target)]),
)
evidence.mkdir(mode=0o700, exist_ok=False)
for name, tool, args in checks:
    command = [sys.executable, "-I", "-X", "utf8",
               str(auditor / "tools" / tool), *args]
    with (evidence / f"{name}.out").open("xb") as out, (
        evidence / f"{name}.err"
    ).open("xb") as err:
        result = subprocess.run(command, cwd=auditor, stdout=out,
                                stderr=err, check=False, timeout=120)
    with (evidence / f"{name}.status").open("x", encoding="ascii") as status:
        status.write(f"{result.returncode}\n")
```

The path example is illustrative; substitute your own existing directories.
Supply the same audience for before and after; check the audit JSON's `profile`
field (`public` is represented by its absence in schema v1). The portable
recipe rejects an invalid audience before creating the evidence directory.
Audience selection affects entry-point advice only; it is not access control.
On POSIX the new directory requests mode `0700`; on Windows, choose a parent
whose ACL already restricts access. The script does not configure ACLs. As in
the shell recipe, the output directory must not already exist, and all paths
and the auditor interpreter must be trusted. Ordinary nonzero checker exits
are recorded without stopping subsequent checks. A launch failure, timeout
or filesystem error stops capture and may leave partial files: inspect them
and use a different new directory for a retry. Never treat partial evidence
as a successful run. The standard-library script requires no additional
packages or model host.

For a current auditor checkout containing `audit_delta.py`, compare valid saved
`audit.out` JSON reports using the [before/after guide](../guides/audit-before-after.md).
Keep coverage changes separate from count changes. For example, the published
[PatchPitch case](patchpitch.md) recorded one fewer informational finding after
adding a contribution guide. That is also a reason to review changed document
selection, not to require identical coverage in every successful intervention.
This observation uses the case's historical counts; no new comparison of its
original JSON reports is claimed. The case's observed first run and remaining
contrast problems matter independently of those counts.

Then go through the [repository checklist](../checklists/repository.md) and the
[first-success checklist](../checklists/first-success.md) by hand. Record each
finding as **obstacle → affected reader → smallest fix → verification**, with a
`file:line`.

### 3. Change the target through its own pull request

- Keep it to a few changes, each with a rationale and a trade-off.
- Follow the target's own contribution rules, checks and review.
- Don't add a contact route, badge or claim the target can't back.

### 4. Snapshot "after"

- The merge SHA and a re-run of the same pinned tools.
- The first-success command repeated in a **fresh clone**, with the **observed**
  output, including at least one failure path.
- Rendering at a narrow width (320 px) in light and dark themes, with a text
  equivalent of what was seen.
- The target's CI run URL for the merge commit.

### 4a. Separate a reproducible browser fixture from a live observation

For a case involving a hosted demo or documentation site, a passing test
against a pinned checkout and a passing test against its public URL answer
different questions. Keep two independent results even when the assertions
are identical. A live site can change between runs without a change to the
test code.

Use the [trade_simulation keyboard-route study](trade_simulation.md#pinned-versus-live-keyboard-routes-observed-2026-12-10-utc)
as a worked example and the [deployment evidence guide](../guides/pages-deployment-evidence.md)
for the separate question of what revision was actually deployed.

1. Serve the reviewed, pinned fixture locally and record the full source SHA,
   exact probe checkout (including a synthetic merge SHA if CI used one),
   browser/runtime versions and fixture entry URL.
2. Run the corresponding live observation independently, recording the final
   public URL, UTC observation time and the same environment details. Do not
   assign the fixture SHA to the live site without deployment evidence.
3. Record the viewport in CSS pixels, actual browser zoom (not simulated by
   shrinking the viewport), color scheme, initial focus, interaction and
   explicit expected result for each scenario. Keep untested combinations
   marked as such. Avoid making a site-specific keyboard order into a
   universal accessibility criterion.
4. Save the actual route, relevant screenshots and sampled resource digests
   even when an assertion fails; retain the failure status. Record whether
   digests came from the browser's actual responses or a later separate
   request. A later request is not an atomic capture of the browser session.
5. Compare the independent results before deciding which component to repair.

| Pinned fixture | Live observation | Next investigation |
| --- | --- | --- |
| Pass | Pass | Report bounded behavior; compare sampled bytes before claiming the same source. |
| Pass | Fail | Investigate target drift, network and live-only conditions before changing the probe. |
| Fail | Pass | Investigate fixture, probe and runtime compatibility; live success does not repair the fixture. |
| Fail | Fail | Inspect common probe/runtime causes as well as independent failure traces. |
| Missing/inconclusive | Any | Preserve partial evidence; do not infer the missing result. |

A resource mismatch is evidence of a difference, not proof of the cause or
the exact deployed commit. Matching sampled resources do not identify all
served content. If the intended interaction changes legitimately, document the
new reader-facing requirement and add a negative case before relaxing the
probe. Do not keep pressing Tab until an arbitrary element happens to activate.

Copy this record for **each** mode and scenario (replace placeholders with
observations; retain NOT RUN when appropriate):

```text
Mode: pinned fixture | live observation
Scenario / reader task:
Observation UTC:
Probe checkout SHA:
Fixture source SHA (comparison baseline for live):
Observed deployment revision or UNKNOWN:
Entry URL / final URL:
OS / runtime / browser versions:
Viewport CSS px / measured zoom / color scheme:
Initial focus / action / expected outcome:
Actual focus route / observed outcome:
Result: PASS | FAIL | INCONCLUSIVE | NOT RUN
Job or command / exit status:
Artifact links / retention date:
Resource path / HTTP status / bytes / SHA-256:
Digest provenance: browser response | separate request | NOT RUN
Scope not tested:
```

Record only public or sanitized evidence; do not publish private URLs,
credentials, session identifiers or sensitive screenshots. Expiring artifacts
are useful diagnostics, not durable evidence by themselves: retain a concise,
dated, non-sensitive observation and its provenance in the case. A passing
record establishes only the tested scenario, not screen-reader support,
physical-device behavior, deployment provenance or complete WCAG conformance.

### 5. Write up `case-studies/<repository>.md`

SHAs, a summary of the diff, the commands, observed versus expected results, and what
was **not** tested. Link it from the table above.

## Rights and quoting

- **Licensed targets** (for example MIT): short quotations with attribution are fine.
  Link to the target rather than copying files.
- **Unlicensed targets**: ideas only. Describe the obstacle and the change in your own
  words, and quote no text, code or images, unless the owner licenses the repository
  first. Being the owner of both repositories doesn't change what a public case may copy
  from an unlicensed one.

## Known tool caveats

- Use BeautifulRepo **v0.2.0 or later** on repositories you don't control. Earlier
  versions on Windows could open a UNC share named by the target
  ([GHSA-9rpm-g83x-47w7](https://github.com/drevendev/BeautifulRepo/security/advisories/GHSA-9rpm-g83x-47w7)).
- Before v0.2.0, `docs_links.py` and `html_navigation.py` without `--root` checked
  BeautifulRepo's own checkout, and `html_navigation.py` failed under `python -I`
  ([#68](https://github.com/drevendev/BeautifulRepo/issues/68)). Always pass `--root`.
- The link checkers don't fetch external URLs. The HTML fragment checker handles
  simple top-level setext headings, but does not fully parse setext paragraphs in
  containers or reference-style links. The Markdown destination checker handles
  bounded one-line reference-style links without checking section anchors. The audit's findings
  are heuristics with stated limits
  ([tools README](../tools/README.md)).
- Counts in tool output, such as destinations or tests, belong to one commit. Record
  them with the SHA, not as lasting facts.
- Rendering checks with viewport emulation are not real devices, and none of these
  steps tests a screen reader. Say so in the "not tested" list.

## Skeleton

```markdown
# <Repository>: <the reader obstacle, in one line>

**Case status, YYYY-MM-DD:** <complete | in progress>; <what is and isn't verified>.

## Target and revisions

- Repository: <link>, licence <SPDX id>.
- Before: `<full sha>` (observed YYYY-MM-DD). After: `<merge sha>`, via <PR link>.
- BeautifulRepo tools: `<pinned sha>` (vX.Y.Z).

## Before

<dated metadata, tags and releases, pinned security policy and observed/unknown
private-reporting status; tool output summary; checklist findings as
obstacle → reader → smallest fix → verification>

## Changes and trade-offs

<each change, why, and what it costs>

## After

<tool re-run; fresh-clone first success with observed output and a failure path;
320 px light and dark with a text equivalent; CI run URL>

## Not tested

<explicit list>
```
