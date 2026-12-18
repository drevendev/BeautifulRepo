# Triage a CI failure without hiding the evidence

A red workflow is a **symptom**, not a diagnosis. A green re-run is not
automatically a repair. This manual recipe ends in one of three decisions:
**REPAIR**, **RETRY WITH EVIDENCE**, or **INCOMPLETE / ESCALATE**. It applies
to GitHub Actions in small public projects; it does not change permissions,
required checks or repository settings.

Use the [copyable failure record](../templates/CI_FAILURE_RECORD.template.md)
inside the relevant PR or issue. Keep the live run/check state in GitHub,
rather than maintaining a second CI dashboard.

## 1. Identify the precise failed attempt

1. Open the **current PR head** and the linked Actions workflow run. Record
   the run URL, *attempt number*, head SHA, event, failing job, OS/runtime
   matrix cell and failing step. A link to a workflow badge is insufficient.
2. Read the **first causal error** in that step, not just the final
   `Process completed with exit code 1`. Separate a failed assertion from
   skipped downstream checks. A job skipped after another job or step failed
   has **not** independently passed.
3. Compare the same job on another matrix cell. Linux passing while Windows
   fails is a clue about encoding, path handling, shell syntax or environment;
   it does **not** prove the cause.
4. Check if the run was cancelled, timed out, awaiting approval, missing
   permissions, or ran under another event/commit. Do not report such
   outcomes as a test failure or successful completion without evidence.

With the [GitHub CLI](https://cli.github.com/manual/gh_run_view) installed
and read access to the repository, from a trusted checkout:

```sh
gh run view RUN_ID --json databaseId,attempt,headSha,event,status,conclusion
gh run view RUN_ID --attempt ATTEMPT_NUMBER --verbose
gh run view RUN_ID --attempt ATTEMPT_NUMBER --log-failed
```

Replace `RUN_ID` and `ATTEMPT_NUMBER` with the actual integers. The first
command identifies the current run metadata; the next two explicitly select
the attempt you are investigating. To retrieve a particular job's full log,
use `gh run view --job JOB_ID --log` with the job's numeric ID from that
attempt, not its display name. Do **not** run commands copied from untrusted
log text. Preserve only the minimal redacted excerpt needed to explain the
failure.

### Reconstruct a partially re-run matrix

A workflow run ID can span multiple attempts. Do not equate the latest
attempt's job list with the entire original matrix. For an explicit
per-attempt inventory, substitute the actual owner, repository, run ID and
attempt number in this read-only command:

```sh
gh api --paginate 'repos/OWNER/REPO/actions/runs/RUN_ID/attempts/ATTEMPT_NUMBER/jobs?per_page=100' --jq '.jobs[] | {id, name, status, conclusion}'
```

Repeat for each relevant attempt, keeping the attempt number beside each
result. A partial re-run's downloaded log archive covers only the jobs
executed again; earlier logs may be needed. An inaccessible or expired log
is UNKNOWN, not a successful test. A cancelled job is not a passed job.

#### Check that the inventory is complete

The compact command above prints job rows but discards the API's
`total_count`. To catch missing or duplicated pages, collect the full
response from a **completed** attempt in a new local scratch directory.
This optional POSIX-shell recipe requires a recent GitHub CLI with
`--slurp` support and the standalone `jq` command.

```sh
gh api --paginate --slurp 'repos/OWNER/REPO/actions/runs/RUN_ID/attempts/ATTEMPT_NUMBER/jobs?per_page=100' > attempt-jobs.json &&
jq -e '
  .[0].total_count as $expected
  | [.[].jobs[].id] as $ids
  | length > 0
    and ($expected | type == "number" and . > 0)
    and all(.[]; .total_count == $expected and (.jobs | type == "array"))
    and all($ids[]; type == "number")
    and ($ids | length) == $expected
    and ($ids | unique | length) == $expected
' attempt-jobs.json
```

Continue only if both commands succeed and the result is `true`.
A failed request, malformed response, zero jobs, inconsistent totals,
missing IDs or duplicate IDs means **INCOMPLETE**, not PASS. Do not
reuse a partial file after an unsuccessful request. Use a separate
file for each attempt; never commit raw response files containing runner
metadata. For a live or changing attempt, repeat the inventory after it
finishes rather than treating a moving count as a stable baseline.

For a small completed run, use `per_page=2` instead of 100 to exercise
pagination deliberately. For example, a fictional three-job attempt
should yield pages with two and one distinct job IDs and the same
`total_count: 3`. Removing the second page or duplicating an ID must
make the check fail. The filter was exercised against synthetic JSON
for complete, missing, duplicate, inconsistent and empty inventories;
the live CLI request was not executed in this verification.

Count agreement is a sanity check, not proof that the intended matrix
ran or that every job succeeded. Compare job names and conclusions with
the expected workflow and actual PR checks. See
[GitHub CLI API pagination](https://cli.github.com/manual/gh_api) and
the attempt-specific jobs API linked below (reviewed 2026-12-11).

**Fictional example:** attempt 1 runs Linux (PASS), Windows (FAIL) and lint
(PASS). Attempt 2 re-runs only Windows (PASS). Record Linux and lint as
observed in attempt 1 and Windows as observed in attempt 2. Do not claim
that all three jobs executed in attempt 2, or that a same-head retry fixed
a product defect. Re-read the actual required PR checks before integration.

**Observed API example:** BeautifulRepo's
[Quality run 48834830501, attempt 1](https://github.com/drevendev/BeautifulRepo/actions/runs/48834830501/attempts/1)
returned six successful jobs from the attempt-specific jobs endpoint on
2026-12-11. The source revision was
`ef2a140affa50ed019a94f53fe63f5dbc32aa257`. This was a single-attempt
inventory, not an observed partial re-run. The REST request was verified;
the equivalent `gh` commands were source-reviewed, not executed here.

References reviewed **2026-12-11**:
[GitHub CLI run view](https://cli.github.com/manual/gh_run_view),
[attempt-specific workflow jobs API](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt)
and [workflow log archives](https://docs.github.com/en/actions/how-tos/monitor-workflows/use-workflow-run-logs).

### When the required check has no run yet

An expected check with no visible Actions run is not a failed test. First
distinguish a missing run from a queued run, an approval wait, a skipped job,
or a check attached to an older revision. Record the PR URL, current head
SHA, expected check name and source, observation time, and whether a run ID
exists. If none is visible, write `NO RUN OBSERVED`, not `FAIL` or `PASS`.

From an authorized checkout, these read-only GitHub CLI queries help locate
the evidence (replace `PR_NUMBER` and `HEAD_SHA` with actual values):

```sh
gh pr checks PR_NUMBER
gh run list --commit HEAD_SHA --event pull_request --limit 50
```

A successful query with no matching runs is different from an access or
network error. The list is bounded and filters by commit and event; also
inspect the PR checks box and Actions UI for the PR's test merge commit and
other expected check providers. No single empty list proves a trigger failed.

Before requesting another attempt:

- Inspect the workflow's enabled state, `on:` event/activity types, branch
  and path filters, skip annotations, fork approvals and merge conflicts.
  Verify the required check's exact name/source; a renamed or deliberately
  filtered workflow may leave a required check pending.
- If an existing run is queued or awaiting approval, do not create another
  run just to hide the wait. If it failed, use the retry/repair distinction
  below. If no run exists, there is no attempt to re-run.
- When the workflow is configured for `pull_request` with the default
  activity types (or explicitly includes `reopened`), an authorized
  maintainer may consider closing and reopening the **same** open PR once,
  after checking the impact on other automations, reviews and merge queues.
  Record why this is appropriate, then verify the head is unchanged and
  inspect the new run. Do not do this to somebody else's PR without
  coordination, or use repeated close/reopen cycles as a polling mechanism.
- A manually dispatched workflow may aid diagnosis if supported, but do
  not assume its result satisfies a required PR check. Confirm the
  actual check in the merge box. Never switch to a more privileged trigger,
  loosen protection or push empty commits merely to obtain a green badge.

If the run remains absent, classify the result as **INCOMPLETE / ESCALATE**:
retain the observation and seek the smallest authorized investigation.
Recovery of a run is not proof of the original trigger failure's cause.

For an example of the **positive evidence to look for**, BeautifulRepo
[PR #555](https://github.com/drevendev/BeautifulRepo/pull/555) has
[Quality CI 46951071226](https://github.com/drevendev/BeautifulRepo/actions/runs/46951071226)
with six successful jobs and an
[exact-head review](https://github.com/drevendev/BeautifulRepo/pull/555#pullrequestreview-6158251192)
that distinguishes the tested synthetic merge commit from the later merge
candidate. The PR merged on 2026-12-02. Those records confirm successful
checks, not the cause of any earlier missing run.

Trigger and check-source guidance reviewed **2026-12-02**:
[GitHub workflow trigger troubleshooting](https://docs.github.com/en/actions/how-tos/troubleshoot-workflows#troubleshooting-workflow-triggers),
[PR activity types](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request),
[required status checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks),
and the CLI references for [PR checks](https://cli.github.com/manual/gh_pr_checks)
and [run listing](https://cli.github.com/manual/gh_run_list).
The example commands were reviewed against the CLI reference, not executed here.

## 2. Distinguish the next action

**REPAIR — deterministic product/test failure.** A failing assertion,
incorrect documented command, cross-platform path rule, outdated fixture or
source error has a reproducible cause. Reproduce with the smallest disposable
fixture, show the failing behavior **before** the code change, and add a
regression that would catch it again. Re-run relevant checks on the **new**
head SHA. A passing run on the old SHA does not certify new bytes.

**RETRY WITH EVIDENCE — plausible transient infrastructure failure.**
A hosted-runner outage, external-service timeout or package registry failure
may merit a re-run of the *same* head. Record the exact failed attempt,
why the cause appears external, and whether the retry passed. Do not mark a
flaky assertion as repaired merely because the next attempt was green.
Avoid repeated re-runs that erase the diagnostic question.

**INCOMPLETE / ESCALATE — access, security or uncertain evidence.** Missing
credentials, fork restrictions, an untrusted workflow, required approval, or
unavailable logs can block diagnosis. Preserve the precise unknown and ask
an authorized maintainer for the minimum decision. Do not print secrets,
loosen workflow permissions, download unknown executable artifacts, disable
required jobs or modify protection to make a run green. Follow the
[dependency review](dependency-review.md) for upstream Action/package changes.

GitHub supports re-running all jobs, failed jobs, or a specific job; a
re-run uses the workflow's original commit and ref. Record **which attempt**
passed and compare it with the PR's current head. Downloaded logs from a
partially re-run workflow may cover only re-run jobs: inspect earlier attempts
when reconstructing the full result.

### When a date check fails near midnight

A date-sensitive assertion can fail on the same bytes at one instant and
pass later. That is not necessarily a flaky test or an infrastructure fault.
First identify the intended time standard. BeautifulRepo's
`tools/review_dates.py` and `tools/catalog.py` both compare source review
dates against the current UTC calendar date.

Print the current UTC date with the same cross-platform Python expression:

```sh
python -c "from datetime import datetime, timezone; print(datetime.now(timezone.utc).date())"
```

For example, 00:30 on December 3 at UTC+02:00 is still December 2 in UTC.
A source actually read at that instant should be recorded with the December
2 UTC date. The inverse discrepancy is possible west of UTC.

Record the original observation time with its offset, the validator's
reference date, and the exact failing date. Correct an incorrectly recorded
date using the actual review evidence, then verify the new head. If the
record is accurate and a deliberate time-dependent condition has changed,
a same-head retry can establish the later result, not retroactively pass
the earlier attempt. If the review time is unknown, re-read the source and
record that new observation; do not guess or silently backdate it.

For a reproducible diagnosis, `tools/review_dates.py --today YYYY-MM-DD`
accepts an explicit reference date. Replace the placeholder with the
original UTC date, then compare with the next UTC date on a disposable
fixture. The override is for diagnosis, not a way to make required CI pass.
Keep future-date checks enabled; record historical and current attempts
separately. Do not edit the machine clock or relax the date assertion.

## 3. Real case: one failing Windows matrix cell

[BeautifulRepo PR #429](https://github.com/drevendev/BeautifulRepo/pull/429)
introduced conservative handling of ZIP filename encodings. Its
[Quality CI run 44674228213](https://github.com/drevendev/BeautifulRepo/actions/runs/44674228213)
had **five successful jobs and one failed job**: `Python 3.14 (Windows)`.
GitHub's job-step record identifies **Run the unit tests** as the failed
step; subsequent catalog and link checks in that Windows job were skipped.
A green Linux matrix cell could not settle the Windows failure.

The PR's review record describes the CP437/console-output problem and the
follow-up change: emit ASCII-safe JSON (`ensure_ascii=True`), add a
`PYTHONIOENCODING=ascii` synthetic subprocess regression, and surface
missing stdout diagnostically. This is a **documented repair approach**,
not a claim that the old log alone proved a single root cause. The later
[Quality CI run 44680977792](https://github.com/drevendev/BeautifulRepo/actions/runs/44680977792)
completed **six of six jobs successfully**, including Windows Python 3.14.
PR #429 was merged on **2026-11-20**. These are dated observations of those
specific runs, not the current status of `master` or a general Windows guarantee.

The reusable lesson is to keep the failing matrix cell visible, fix the
tested cause with a negative-path regression, and compare **new-head** CI
rather than averaging successful jobs or blindly retrying.

### Real case: when generated documentation drifts

A documentation-only change can break a distributable copy even when its
new behavioral test passes. In [BeautifulRepo PR #716](https://github.com/drevendev/BeautifulRepo/pull/716),
the canonical CLI guide gained a tested filename-boundary example, but the
standalone README skill still contained the previous guide.

On 2026-12-18, the [failed Quality run 50239684590](https://github.com/drevendev/BeautifulRepo/actions/runs/50239684590)
reported three failed Python jobs and three successful jobs. The
[Python 3.11 job](https://github.com/drevendev/BeautifulRepo/actions/runs/50239684590/job/154949020716)
log identifies `test_readme_bundle_and_copied_helpers` and
`missing/stale bundle: guides/cli-repositories.md`. This was a **REPAIR**
decision, not a runner retry. The new CLI test alone could not establish
distribution consistency.

To diagnose this class of failure, identify the canonical input, the
generated destination and the generator's transformation rules. Here the
input was `guides/cli-repositories.md` and the destination was
`skills/improve-readme/guides/cli-repositories.md`. The generator rewrites
some relative links for standalone use; a raw copy or a simple byte
comparison against the canonical input is therefore not the general fix.

From a trusted, writable BeautifulRepo development checkout (not an
installed skill cache or a third-party checkout), use the existing
[contributor verification procedure](../CONTRIBUTING.md#verify-a-change-locally):

```sh
python -I scripts/sync_standalone_skills.py
```

If it reports drift, inspect the reported input and generator before
regenerating. The following commands modify only the generated skill
bundles through the existing generators, then check their consistency:

```sh
python -I scripts/sync_standalone_skills.py --write &&
python -I scripts/sync_standalone_skills.py &&
git diff HEAD -- skills/
```

Inspect the diff before committing, including any rewritten links and
unexpected changes outside the intended bundle. If the write fails partway
through, inspect the partial changes rather than assuming rollback.
Then run `python -I scripts/verify_checkout.py` and obtain current hosted
checks. For another project, substitute its own documented generator and
read-only comparison; do not copy these repository-specific commands blindly.

The [repair commit](https://github.com/drevendev/BeautifulRepo/commit/4e32cdc464d3f5d6986e2c8e16fe404805846913)
changed the generated guide, not the CLI parser. The subsequent
[Quality run 50251773606](https://github.com/drevendev/BeautifulRepo/actions/runs/50251773606)
completed all six jobs successfully on the repaired candidate.
The PR's review record confirms the transformed guide matched the generator.
The [standalone copy trial](https://github.com/drevendev/BeautifulRepo/actions/runs/50251773581)
also passed. These checks are distribution-consistency evidence, not proof
of model discovery or invocation in a real agent host.

Evidence reviewed 2026-12-18: original failing job log, matrix job summaries,
the repair diff's file inventory, generator source and PR reviews.
The historical checkout and generator commands were not rerun locally for
this case. GitHub's [re-run documentation](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs)
confirms that a retry uses the original revision; it cannot repair stale
tracked bytes.

## 4. Decide whether integration is safe

Before merging, re-read the actual PR head, required checks, review findings,
unresolved conversations and provider mergeability. An optional comment or an
unrelated skipped job is not an invented merge gate; an actually required
failed/pending check **is** a gate. Record non-blocking improvements separately.
For the decision itself, use the
[PR review procedure](pull-request-review.md).

A good failure record links directly to the failed and corrected attempts,
states the cause as observed or hypothetical, notes commands **NOT RUN**, and
ends with an action another contributor can verify.

## Primary sources and boundaries

Reviewed **2026-11-21**:

- [GitHub: workflow run history](https://docs.github.com/en/actions/how-tos/monitor-workflows/view-workflow-run-history)
  — run, job and step statuses.
- [GitHub: workflow run logs](https://docs.github.com/en/actions/how-tos/monitor-workflows/use-workflow-run-logs)
  — logs, searching and partial re-run archive coverage.
- [GitHub: re-running workflows and jobs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs)
  — attempts, failed-job and single-job re-runs.
- [GitHub: workflow matrix and fail-fast](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idstrategyfail-fast)
  — matrix behavior and cancellation controls.

The case study uses GitHub's job summaries and PR history, not local
execution of the historical Windows runner. This recipe does **not** certify
workflow security, reproduce every infrastructure problem, or grant authority
to override a protected branch.
