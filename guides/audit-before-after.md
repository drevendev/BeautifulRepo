# Compare repository entry-point audits without claiming a beauty score

When you improve a README, license or contribution route, you can compare **two
saved BeautifulRepo audit reports**. The [audit](repository-audit.md) inspects
selected entry-point documents, not the whole repository or its rendered UI.
The comparison counts rule occurrences by **severity and rule ID**; it does
not claim to know whether a finding at a particular line was truly fixed.

## Run against two stable snapshots

From a BeautifulRepo checkout with Python 3.11+, create two ordinary local
checkout directories for the revisions under review. Choose the audit profile
(public, internal or private) explicitly and use **the same** profile for
both snapshots. These commands only read the snapshots and print JSON. The shell
redirects the reports to files outside the target repositories:

~~~sh
python -I tools/repo_audit.py /path/to/before --profile public --format json --fail-on never > before.json
python -I tools/repo_audit.py /path/to/after --profile public --format json --fail-on never > after.json
python -I tools/audit_delta.py before.json after.json
python -I tools/audit_delta.py before.json after.json --format json
python -I tools/audit_delta.py before.json after.json --format markdown > audit-delta.md
~~~

Replace the paths with real, immutable checkouts; record their **full Git commit
SHAs** alongside the report files in your case-study notes. The audit flag
--fail-on never lets you save complete evidence even when the input has audit
errors. It does **not** turn those findings into passes or change the report.
Check each command's exit code and stderr before treating its output as evidence.

For a tiny self-contained demonstration, the [repository-audit
walkthrough](../examples/repository-audit/README.md) has fictional before/after
sources and explicitly leaves unresolved warnings. Do not present those
examples as measurements of another project's deployed software.

For a pull request or case study, the Markdown format produces a copyable
severity table, changed-rule table and coverage notice. Review the result
before pasting it into a public discussion. No source filenames or finding
messages are copied into the generated Markdown, but the saved JSON reports
may contain private paths. Markdown uses the same input validation and exit
codes as the text/JSON views; it cannot certify that either report is genuine.
On rejection, known violations such as a redirected report, oversized evidence or
duplicate JSON keys retain a specific error category without printing the
input path. Unreadable files and generic JSON parsing errors still receive a
path-free generic message; no diagnostic authenticates the report.

## Optional: prepare both snapshots without switching your working branch

For a **trusted local Git repository** with both revisions already available,
use detached [Git worktrees](https://git-scm.com/docs/git-worktree)
(documentation reviewed 2026-11-25). This avoids switching your current branch
or stashing its edits. Git creates checkout files and updates its worktree
metadata: this preparation is not read-only. Checkout can invoke configured
hooks or filters; do not use this recipe for an untrusted Git environment.

Run from a clean, reviewed BeautifulRepo checkout. Replace all four example
values below. Choose a new evidence directory with an existing parent,
outside both repositories, in a location appropriate for private reports.
These POSIX shell commands stop on the first failure and preserve partial
evidence for inspection; do not continue using a failed preparation.

~~~sh
target='/absolute/path/to/target'
before='BEFORE_COMMIT'
after='AFTER_COMMIT'
evidence='/absolute/path/to/new-audit-evidence'

(
  set -eu
  python -I - "$target" "$evidence" <<'PYTHON'
import subprocess
import sys
from pathlib import Path

target, evidence = map(Path, sys.argv[1:])
if not target.is_absolute() or not evidence.is_absolute():
    raise SystemExit("use absolute target and evidence paths")
target, evidence = target.resolve(), evidence.resolve()
if not target.is_dir() or not evidence.parent.is_dir():
    raise SystemExit("target and trusted evidence parent must exist")

def git_root(directory):
    root = subprocess.check_output(
        ["git", "-C", str(directory), "rev-parse", "--show-toplevel"], text=True
    ).rstrip("\n")
    return Path(root).resolve()

if any(evidence.is_relative_to(root) for root in (git_root(Path.cwd()), git_root(target))):
    raise SystemExit("evidence must be outside both checkouts")
PYTHON
  umask 077
  before_sha=$(git -C "$target" rev-parse --verify --end-of-options "$before^{commit}")
  after_sha=$(git -C "$target" rev-parse --verify --end-of-options "$after^{commit}")
  mkdir "$evidence"
  printf 'before=%s\nafter=%s\n' "$before_sha" "$after_sha" > "$evidence/revisions.txt"
  git -C "$target" worktree add --detach "$evidence/before" "$before_sha"
  git -C "$target" worktree add --detach "$evidence/after" "$after_sha"
  test "$(git -C "$evidence/before" rev-parse HEAD)" = "$before_sha"
  test "$(git -C "$evidence/after" rev-parse HEAD)" = "$after_sha"
  git rev-parse HEAD > "$evidence/auditor-revision.txt"
  python -I tools/repo_audit.py "$evidence/before" --profile public --format json --fail-on never > "$evidence/before.json"
  python -I tools/repo_audit.py "$evidence/after" --profile public --format json --fail-on never > "$evidence/after.json"
  python -I tools/audit_delta.py "$evidence/before.json" "$evidence/after.json" --format markdown > "$evidence/delta.md"
)
~~~

The preflight rejects relative paths, missing directories and an evidence path
that resolves inside either Git checkout, including when the target path names
a subdirectory. It runs before creating the evidence directory or adding any
worktree. The restrictive umask limits new evidence permissions on POSIX; it
does not verify the parent directory's access policy. Use stable, trusted paths:
this is not protection against concurrent filesystem changes.

Only use the generated delta if the block succeeds. Use the same profile in
both commands; select the internal or private profile for those targets.
Worktrees contain tracked checkout content, not uncommitted edits, ignored
local configuration or initialized submodule content. Review that limitation
before comparing results. Keep the reports and revision records together;
a recorded auditor SHA identifies the commit, not uncommitted auditor edits.

After reviewing the evidence, remove only the two linked worktrees:

~~~sh
git -C "$target" worktree remove "$evidence/before"
git -C "$target" worktree remove "$evidence/after"
~~~

Do not add `--force` if removal refuses a dirty worktree. Inspect and preserve
any local changes first. The reports and revision records remain in the
evidence directory; review their confidentiality before sharing.

## Interpreting the output

The tool prints the before and after totals for error, warning and info,
then only rules whose **occurrence counts changed**. For example, a line of
“WARNING [readme.placeholder]: 2 -> 1 (-1)” would say exactly that one fewer
placeholder warning was detected. It does **not** establish which placeholder
was repaired or whether the final README is better. If coverage_changed is
true, the tool reports which **entry-point roles** changed (README,
license or contribution document) and whether the set of inspected files
changed, including before/after file counts. It deliberately withholds the
actual filenames to avoid echoing private report paths. A switch between two
files can have identical counts; compare both saved reports privately to
understand the cause. Even unchanged coverage does not prove that two checkouts
have identical runtime behavior.

For reproducibility, use the same pinned BeautifulRepo audit implementation on
both snapshots. The comparison validates source schema v1 and equal audit
profiles, but cannot establish that two JSON files came from that same tool
version. Record its commit SHA independently. For a real case, accompany the
counts with a human-reviewed diff, actual checkout or browser observations,
remaining findings and known limits.

## Optional: signal increasing rule counts in a local check

When comparing two reports with comparable coverage, opt in to a nonzero
exit code for increased rule counts:

~~~sh
python -I tools/audit_delta.py before.json after.json --format markdown --fail-on-increase warning
~~~

The command still prints the complete comparison. Exit 1 means at least one
individual rule count increased at the selected severity or above: `error`
checks errors; `warning` checks errors and warnings; `info` checks all three.
A decrease in another rule does not cancel an increase. The default `never`
preserves report-only behavior. Exit 2 still indicates invalid evidence or
arguments.

This is an optional count-based signal, not a new repository merge gate.
An unchanged count can hide different findings; changed coverage can distort
counts in either direction. Review coverage and source evidence separately,
even when the command exits 0. Do not use the exit code as proof of repaired
behavior or to block a contribution without an explicit local policy.

## Optional: require no remaining findings at a selected severity

A count-increase policy lets a team improve a noisy baseline gradually, but
it also permits unchanged errors. Once the team is ready to require a clean
result at a chosen severity, add the **Unreleased** after-report signal:

~~~sh
python -I tools/audit_delta.py before.json after.json --format markdown --fail-on-after error
~~~

Exit 1 means the after report still contains at least one error. Use
`warning` for errors and warnings, or `info` for all three severities.
The default `never` leaves the comparison report-only. Findings that were
present only before the change do not trigger this signal. For example,
reducing two warnings to one passes an increase-only policy but still
fails `--fail-on-after warning`.

This signal is independent of count increases, coverage changes and unread
documents; combining flags uses OR and still prints the complete report.
Invalid evidence exits 2. A clean after-report threshold does not establish
complete inspection, genuine evidence or a better rendered experience.
Choose the local policy explicitly and review coverage separately.

## Optional: require specific rule IDs to be absent

A team may want to eliminate README placeholders before requiring all warnings
to disappear. Use the Unreleased repeatable `--fail-on-rule RULE` option:

~~~sh
python -I tools/audit_delta.py before.json after.json --fail-on-rule readme.placeholder --fail-on-rule heading.skipped_level --show-signals
~~~

Exit 1 means at least one selected exact rule ID occurs in the after report,
at any severity, even if its count decreased. A rule found only in the before
report does not trigger it. Matching is exact, not a prefix or glob; duplicate
selections are deduplicated and listed in rule-ID order with `--show-signals`.
Other enabled policies still combine using OR, and the full comparison is printed.

Rule IDs must match the saved-report syntax (lowercase initial letter, then
lowercase letters, digits, underscores, dots or hyphens; at most 80 characters).
Malformed IDs exit 2. A syntactically valid but absent ID does not trigger
the policy, even if misspelled or unavailable in the selected auditor version.
Check the spelling and applicability against the pinned auditor before adopting
a policy. Exit 0 does not establish that the rule ran or that coverage is complete.
Use `--fail-on-unread-documents` when successful reads are also required.

### Prevent regressions in selected rules

If a repository already has README placeholders, you may want to stop adding
new ones without requiring every existing placeholder to disappear first.
Use the Unreleased repeatable `--fail-on-rule-increase RULE` option:

~~~sh
python -I tools/audit_delta.py before.json after.json --fail-on-rule-increase readme.placeholder --show-signals
~~~

For each selected exact rule ID, this policy triggers when its count increases
in any individual severity bucket (error, warning or info). For example, two
existing warnings remaining two warnings do not trigger it; two becoming three
do. A severity redistribution can trigger it even if the total decreases:
two warnings becoming one info finding adds an info finding. Unrelated rule
increases do not trigger this policy. Use `--fail-on-rule` instead when the
selected rule must be entirely absent from the after report.

Matching, validation, deduplication and OR composition follow the same rules as
`--fail-on-rule`. These are count comparisons, not proof that the same findings
persisted or that all relevant documents were inspected.

### See which rules still have findings

An unchanged rule is normally absent from the changed-rule table. When
reviewing a failing after-report threshold, opt in to the complete remaining
rule inventory:

~~~sh
python -I tools/audit_delta.py before.json after.json --format markdown --fail-on-after warning --show-remaining
~~~

The additional table lists every severity/rule pair present in the after
report, including unchanged counts and newly introduced rules. Removed rules
are absent from this table (they remain in the changed-rule table).
JSON adds a `remaining` array of objects with `severity`, `rule_id` and
`count`; text prints the same inventory. The list is ordered by severity,
then rule ID. It contains no paths or finding messages. An empty list means
no findings were reported, not that inspection was complete. This Unreleased
display option does not change default output, exit codes or any threshold.

### Explain the selected exit signals

When several opt-in policies are combined, use the Unreleased
`--show-signals` option to identify which ones triggered:

~~~sh
python -I tools/audit_delta.py before.json after.json --format markdown --fail-on-increase warning --fail-on-after error --fail-on-coverage-change --show-signals
~~~

Each enabled policy is listed as triggered or not triggered, with its selected
severity or exact rule ID where applicable. JSON adds a `signals` array with
`option`, `value` (severity, rule ID or null for a switch), and boolean
`triggered` fields. Disabled
policies are omitted. An empty array means no opt-in policies were selected,
not that the audited repository passed a quality gate.

The option works with `--show-remaining`; it changes neither exit codes nor
the default output. Invalid evidence still exits 2 without a comparison.
A triggered signal is a reason for review, not proof of a bad repository.

## Optional: require unchanged audited-document coverage

For a local regression check that should stop for review when the selected
documents change, combine the two opt-in signals:

~~~sh
python -I tools/audit_delta.py before.json after.json --format markdown --fail-on-increase warning --fail-on-coverage-change
~~~

The coverage flag alone exits 1 when an entry-point role or the inspected-file
selection changes, even if every rule count decreases or stays the same.
With both flags, **either** signal triggers exit 1; the complete comparison
is still printed. Check the coverage notice and changed-rule rows to
distinguish the reasons. Invalid evidence still exits 2 without a report.
Neither flag changes the default report-only mode.

For example, adding a missing LICENSE may be a deliberate improvement and
still trigger the coverage signal. Review the source diff and evidence
before accepting such a change; do not treat the signal as a defect or a
universal merge requirement. Unchanged coverage is only a comparison of
the recorded document roles and file selection, not proof of equivalent
content, an identical auditor revision or a valid measurement.

## Optional: require successful reads of selected documents

Two reports can have identical coverage and still omit the same unreadable
README. A coverage-change check alone cannot catch that situation. The text
and Markdown reports now identify selected-but-unread roles for each snapshot
without disclosing paths. JSON adds ordered `unread_document_roles_before`
and `unread_document_roles_after` lists inside `coverage_details`.

~~~sh
python -I tools/audit_delta.py before.json after.json --format markdown --fail-on-unread-documents
~~~

This optional signal exits 1 if either report selected a document but did
not record a successful read, even when coverage and counts are unchanged.
A role with no selected document is not an unread document: missing README,
license and contribution surfaces remain the audit's separate findings.
For example, two reports selecting README but listing no inspected files
produce both unread notices and exit 1 with this option; an intentionally
absent contribution document does not trigger it. An empty role list is not
proof that every needed document exists.

The flag composes with the two earlier optional signals using OR, leaves
the full comparison on stdout, and preserves exit 2 for invalid evidence.
It is an Unreleased CLI option, not a new merge gate or a claim that the
reported reads were authentic.

## Preserve the comparison and its exit status in CI

The optional signals are available in **Unreleased** source, not the
v0.2.0 Action. Start with report-only runs; inspect typical changes before
choosing a regression policy. Use the same reviewed, pinned auditor for both
reports, separate from the target PR checkout. Do not execute a PR-controlled
copy of the auditor or use a privileged fork-PR workflow. See the
[adoption guide](adopting-the-checks.md) for the runner trust boundary.

When a team opts into both signals, a shell with `set -e` would normally
stop at the first nonzero status. Capture it explicitly so the job retains
the comparison for review without turning failures into passes. From the
trusted BeautifulRepo checkout, with fresh reports in a private, writable
evidence directory (replace the example path), this Bash step leaves the
Markdown on disk and propagates the original command status:

~~~bash
evidence='/absolute/path/to/audit-evidence'
status=0
python -I tools/audit_delta.py "$evidence/before.json" "$evidence/after.json" \
  --format markdown --fail-on-increase warning --fail-on-coverage-change \
  > "$evidence/delta.md" || status=$?
case "$status" in
  0) printf '%s\n' 'No opted-in signal; review the evidence.' ;;
  1) printf '%s\n' 'Review required: inspect report and stderr.' >&2 ;;
  2) printf '%s\n' 'Invalid evidence or arguments; regenerate or repair.' >&2 ;;
  *) printf '%s\n' 'Comparison did not complete normally.' >&2 ;;
esac
exit "$status"
~~~

Run this in its own CI step, not in an interactive shell you intend to keep
open. A shell redirection failure or an abnormal interpreter exit is not an
audit finding: check stderr and confirm the report is complete before
interpreting a status of 0 or 1. Status 2 or an unexpected exit must not be
treated as a valid comparison. Avoid `|| true`, which hides both signals
and invalid evidence.

For example, a new warning with unchanged document selection calls for
review of the source change. A newly added contribution guide may instead
trigger the coverage signal even though it helps readers. Inspect that
change and approve a new baseline deliberately rather than automatically
resetting it to silence the job. A profile mismatch is invalid evidence,
not a regression to waive. Keep the original reports and revision records
private; the Markdown can be reviewed for sharing, but this recipe does
not post or upload it. A separate later artifact step, if needed, must
respect the repository's data-retention and access policy.

## Safety and limits

[audit_delta.py](../tools/audit_delta.py) uses Python's standard library,
reads at most **1 MiB per report** and 4,096 findings, rejects
symlinked lexical parent paths, detected Windows reparse points, nonregular
reports, duplicate JSON object keys, non-standard numeric literals (`NaN`,
`Infinity`, `-Infinity`), contradictory summary counts,
unsupported profiles and mismatched profiles. Selected document paths must be
nonempty and distinct; inspected files must be a unique subset of those paths.
A selected but unreadable document may legitimately be absent from the
inspected-file list. Contradictory coverage exits 2 without a partial comparison
or filenames in the diagnostic. This checks internal consistency, not report
authenticity. This path check is a preflight,
not a race-resistant sandbox or a guarantee for unusual filesystem features. It does not invoke Git,
run target code, contact a network, modify inputs, discover repositories or
include input document paths/messages in its output. Exit code **0** means
structurally comparable reports with no triggered optional signal,
not an improvement; **1** means an opted-in rule-count increase, remaining after-report finding,
coverage change or selected-but-unread document signal was triggered; **2** means
invalid or unreadable evidence or arguments. It is not a content or security scanner, visual test,
accessibility certification, release signal or ranking system. Reports
themselves may contain relative filenames and metadata: review them before
sharing, especially for private repositories.
