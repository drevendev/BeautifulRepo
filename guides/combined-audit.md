# Run all three offline checks together

BeautifulRepo includes three independent, zero-dependency checkers: the
[entry-point audit](../tools/repo_audit.py), the
[relative Markdown destination checker](../tools/docs_links.py), and the
[HTML/fragment navigation checker](../tools/html_navigation.py).

The [combined audit](../tools/audit_bundle.py) invokes **those actual scripts**
in sequence. It preserves their individual observations and failure states;
it does **not** invent a repository beauty score or replace the underlying tools.

## First run

Use Python **3.11+**, Git and a stable local target. From the **parent
directory** containing your target as `your-repository/`, clone the tools
beside it and check out a reviewed, immutable development snapshot. Paste the
whole Bash block at once; a failed setup command or Python version check
prevents the audit from running:

```bash
git clone https://github.com/drevendev/BeautifulRepo.git &&
cd BeautifulRepo &&
git checkout --detach e494a0d5be90dd718db4a25e777aba8abc295ecf &&
actual=$(git rev-parse HEAD) &&
test "$actual" = "e494a0d5be90dd718db4a25e777aba8abc295ecf" &&
python -I -c 'import sys; sys.exit("Python 3.11+ required") if sys.version_info < (3, 11) else print(sys.version.split()[0])' &&
python -I tools/audit_bundle.py ../your-repository --fail-on never
```

After successful setup (including the exact SHA check), you can separately
request JSON from the same checkout, even if the first audit found broken links:

```bash
python -I tools/audit_bundle.py ../your-repository --format json
```

Replace `your-repository` with your real sibling folder. The detached pin
ensures the commands use the same source revision rather than a moving
`master` branch. It is **not** a new release: the released `v0.2.0`
Action does not include `audit_bundle.py`. `git clone` fetches from
GitHub; the Python checkers do not fetch external URLs or run target code.
Inspect the exit status of each Python command before treating its output
as complete. The local CI clone smoke exercises its tested branch HEAD.
A separate [public clone trial](working-proof.md) verified this exact documented
pin on Ubuntu and Windows on 2026-11-27 using a synthetic target.


## Windows PowerShell first run

From the **parent directory** containing `your-repository\` (rename that
placeholder to the folder you actually own), clone BeautifulRepo beside it.
Paste the whole PowerShell block at once to run the same **read-only**,
dependency-free checker. A failed prerequisite or SHA mismatch stops the
block before the audit runs:

```powershell
& {
    $PSNativeCommandUseErrorActionPreference = $false
    Get-Command git, python -ErrorAction Stop | Out-Null
    git clone https://github.com/drevendev/BeautifulRepo.git
    if ($LASTEXITCODE -ne 0) { throw "Git clone failed" }
    Set-Location -LiteralPath .\BeautifulRepo -ErrorAction Stop
    git checkout --detach e494a0d5be90dd718db4a25e777aba8abc295ecf
    if ($LASTEXITCODE -ne 0) { throw "Pinned checkout failed" }
    $actual = git rev-parse HEAD
    if ($LASTEXITCODE -ne 0) { throw "Git SHA lookup failed" }
    $actual = "$actual".Trim()
    if ($actual -cne "e494a0d5be90dd718db4a25e777aba8abc295ecf") { throw "Unexpected Git SHA" }
    python -I -c "import sys; print(sys.version.split()[0]); sys.exit(0 if sys.version_info >= (3, 11) else 1)"
    if ($LASTEXITCODE -ne 0) { throw "Python 3.11+ required" }
    python -I .\tools\audit_bundle.py ..\your-repository --fail-on never
    $LASTEXITCODE
}
```

Use Python **3.11 or later**; the isolated version probe rejects older
interpreters. The final PowerShell expression prints the audit's native
process status: **0** when the selected threshold is clear, **1** for
broken local links or threshold-reaching findings, **2** for invalid roots or
incomplete evidence. The result also ends with `Exit N:`. PowerShell does
not automatically stop a session when a native command exits nonzero. The
block checks setup commands explicitly and allows the audit to report 1 or 2
without treating either as a successful check. `--fail-on never` only makes *entry-point*
findings advisory, not broken local links. If `python` is unavailable, install
Python 3.11+ and ensure its command is on PATH; do not substitute a different
unchecked interpreter or install packages into the target.

The pinned checkout is a reviewed development snapshot, not a new stable
release. Its [six Quality CI checks](https://github.com/drevendev/BeautifulRepo/actions/runs/45364559651)
completed successfully on the exact pinned source (2026-11-24). The pin
includes hard-link and path-redirection protections and readable diagnostics
in legacy console encodings. The [Windows public clone job](https://github.com/drevendev/BeautifulRepo/actions/runs/46069638330/job/140743219531)
also verified this exact remote pin and the audit CLI against a synthetic target
on 2026-11-27. This is distinct from the local sibling-clone PowerShell smoke
and the setup control-flow test with mocked native commands. The public clone
job does not execute the full PowerShell block above; an actual first-time
end-user PowerShell session remains unobserved. The audit
does not edit either checkout. Do not run it on a sensitive private target
without first reviewing what source paths and diagnostics its output reveals.

For an optional **standalone HTML report** from the same three checks, redirect
stdout **outside** the target checkout:

```bash
python -I tools/audit_bundle.py ../your-repository --format html > audit-report.html
```

This retains exit codes 0/1/2 even when redirecting stdout. It creates one
local HTML document with semantic headings and lists, browser light/dark
system colors, no scripts, and no external assets or web requests. Path and
diagnostic strings (including terminal control characters) are escaped, but
**filenames and messages may still be sensitive**. This is a source-evidence
view, not a manual browser/accessibility certification. Invalid roots emit
stderr and exit 2 with no HTML; a shell redirect may still create an **empty**
report file. Check the exit status and content before sharing.

The default entry-point threshold is `error`. Use `--fail-on warning` to
include entry-point warnings in the exit status, or `--fail-on never` for an
advisory entry-point review. **Neither option suppresses broken local links**
reported by either link checker.

When a repository contains vendored or generated Markdown sources that should
not be audited, repeat `--exclude GLOB` to skip their sources in **both link
checkers**. The syntax follows the underlying local link checkers, matching
root-relative file or directory paths; excluded files remain valid destinations
from included documentation. This option does **not** change entry-point checks:

```bash
python -I tools/audit_bundle.py ../your-repository --exclude vendor --exclude "build/**"
```

Review exclusions carefully: they reduce link-check coverage, not findings
inside the entry-point audit. The JSON per-checker source counts show the scope.

- Exit **0**: all three checkers completed and the chosen threshold was clear.
  Warnings and information can still appear.
- Exit **1**: one or both link checkers found issues, or the entry-point
  threshold was reached. Inspect the actual rule and source location.
- Exit **2**: incomplete evidence (invalid root, failed checker, output
  overflow). Treat the entire combined result as **inconclusive**,
  even if another checker completed.

The JSON report is deterministic for the same stable checkout and tool
revision. It has `schema_version: 1`, an `exit_code`, a `coverage` warning,
and separate `checks`: `entry_points`, `markdown_links`, and
`html_navigation`. The entry-point result contains its unchanged nested
`repo_audit.py` report; link results retain their native diagnostics and inspected-source counts. A `state: incomplete` entry has a generic reason
instead of pretending an unrun or truncated check passed.

In Unreleased source, saved text, JSON and HTML reports identify the selected
entry-point failure threshold (`error`, `warning`, or `never`), even when a
checker is incomplete. JSON adds `entry_point_threshold` to schema version 1;
it is `null` when `--only` selects a link checker. Older reports without this
field do not establish which threshold was used. This is not a record of the
full invocation: retain the exact command, tool revision and any exclusions
alongside the report. Local-link findings still fail independently of the
entry-point threshold.

## Diagnose competing entry-point documents

In **Unreleased** source, use the same opt-in candidate inventory as the
[standalone audit](repository-audit.md) while retaining both link-check results:

```bash
python -I tools/audit_bundle.py ../your-repository --format json --document-candidates
```

Use a reviewed checkout containing the option; the older first-run pin above
does not support it. The nested `checks.entry_points.report.document_candidates`
mapping lists local README, license and contribution candidate paths in selection
order. It does not read alternative documents for the entry-point audit,
establish hosted rendering, or expand the link checkers' independent scope.
Both link checkers still inspect their normal Markdown sources. The default
report, thresholds and exit codes remain unchanged. The inventory is included
in the existing per-checker output cap; excess evidence is incomplete, not
truncated. The option requires JSON and cannot be combined with a link-only
`--only` selection. It is not an input of the released Action. The separate
[development MCP adapter](local-mcp.md) supports candidate inventory as a
startup option, not as a model tool argument.

### Worked triage: the wrong README and a broken guide link

Suppose a checkout has `.github/README.md`, `README.md` and `README.txt`.
The root README links to an existing guide, but `docs/broken.md` links to
an absent `missing.md`. Inspect the combined JSON in this order:

1. Check the command's exit status and each check's `state`. Exit 2 or an
   incomplete check is not a clean result. Do not infer missing documents
   from an absent report.
2. In `checks.entry_points.report.document_candidates.readme`, expect
   `[".github/README.md", "README.md", "README.txt"]` for this fixture.
   The first is selected by the local auditor. The other entries identify
   possible competing introductions; they are not additional audited READMEs.
3. Inspect the independent link-check diagnostics. The missing destination
   in `docs/broken.md` still causes combined exit 1, even with
   `--fail-on never`. Repair that link separately from the reader-facing
   README. Do not delete an alternative document just to shorten the inventory.
4. Review the intended entry point at the same revision and follow its rendered
   reader routes before claiming a front-page improvement. GitHub's documented
   precedence is `.github`, repository root, then `docs`; the local inventory
   is not a rendered-page observation.

The fictional fixture and expected order/exit code are exercised by
`test_document_candidates_match_direct_audit_without_changing_links` in
[the combined-audit regressions](../tests/test_audit_bundle.py), for public,
internal and private profiles. The test also asserts that adding the inventory
changes no other report field. This is a source-level troubleshooting example,
not a new host or visitor trial. See [GitHub's README documentation](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes)
(reviewed 2026-12-17) for the hosted selection rule. Keep saved reports private
until their paths and diagnostics have been reviewed.

## Audit a private or internal repository

The combined CLI in **Unreleased** source now accepts the same audience
profiles as the [entry-point audit](repository-audit.md#choose-a-profile-explicitly).
Choose the audience yourself; the tool never detects GitHub visibility.
From a reviewed BeautifulRepo checkout containing this option (not the older
immutable first-run pin above):

```bash
python -I tools/audit_bundle.py ../team-repository --profile internal --fail-on warning --format json
```

Use `private` for a private project and `public` (the unchanged default)
for a public project. In a synthetic README with a recognizable owner
section but no dedicated license, the private/internal profile reports
`license.missing` as informational instead of a warning. A missing owner
section can still produce a warning. Do not invent a license or contact
to clear either finding.

The profile changes only the entry-point audit; both local-link checkers
retain exactly the same scope and failure behavior. An unresolved link
still produces exit 1 even with `--fail-on never`. Non-public profiles
are rejected with exit 2 when `--only` selects a link checker, because
no entry-point audit would run. JSON preserves the native nested
`report.profile` field for non-public reports; text and HTML identify the
selected non-public profile. If the entry-point check is incomplete, JSON
instead records `checks.entry_points.requested_profile` for a non-public
selection; text and HTML label it as requested, not verified. Exit 2 still
means incomplete evidence, even if both link checks pass. Keep the same
profile when comparing reports.

The pinned first-run checkout above does not expose this combined option.
If you are using that pin, run the entry-point audit separately with
`python -I tools/repo_audit.py ../team-repository --profile internal`
and the two local link checkers independently. Neither the new combined
option nor the older profile is evidence of actual access rights.

## Boundaries and privacy

The wrapper imports only the three fixed, checked-in Python checker modules,
never the target project. It launches **no subprocesses or network clients**.
Per-checker structured results are capped at 128 KiB; an excess is
**incomplete**, never silently truncated into a success. This is a returned
result cap, **not** a time, memory or filesystem-usage bound. The individual
checkers retain their own documented scan limits and syntax gaps. Use a stable,
ordinary local checkout, not an adversarial filesystem. The combined audit
rejects a root reached through a symlink or Windows reparse-point ancestor,
including a redirect hidden before `..`, before running any checker. Use the
real checkout path instead of an alias. This is a one-time root preflight,
not a defense against concurrent filesystem replacement or against unsafe
links inside the checkout; the underlying checkers retain their own rules.

All three tools read repository-owned files locally. None intentionally
fetches remote links. This wrapper is **not** a security boundary against a
hostile or concurrently changing filesystem, an MCP server, an accessibility
certification, a Markdown renderer, or a hosted scanner. It cannot detect
whether external websites are reachable or whether an agent will transmit
tool results to a model provider.

In the human-readable report, unprintable Unicode control/format characters
from filenames or diagnostics are escaped on the same physical line (for
example, a newline becomes \u000a and an ANSI escape becomes \u001b).
Ordinary printable Unicode is preserved where stdout can encode it. In the
pinned development source above, characters unsupported by a legacy console
or redirected stdout encoding are emitted as backslash escapes instead of
crashing the text report. JSON mode
still uses ASCII-safe JSON string escapes. This prevents a source filename from forging extra terminal
report lines; it does not make hostile filesystem traversal safe.

Reports can contain filenames, link targets and other project-sensitive
details. Review before sharing; avoid running on confidential material
without understanding that exposure. The wrapper does not create files
inside the checked repository or change repository settings.

For a single machine-readable entry-point report, continue to use
[repo_audit.py](../tools/repo_audit.py) directly. For detailed checker
contracts, see [the tools reference](../tools/README.md).
