# A small, reproducible maintenance workflow

A useful change should leave another maintainer able to reproduce its result.
Keep the scope clear, capture failures before fixing them, and make review evidence
specific to the changed code. More checkboxes are not automatically better.

## 1. Find the smallest useful outcome

Read the [roadmap](../ROADMAP.md) and existing issues or pull requests before
starting another implementation. A duplicate effort creates review work without
creating another reader benefit. State the expected visible result and a practical
failure case; use the [first-success checklist](../checklists/first-success.md).

## 2. Run the relevant checks

From the BeautifulRepo root, with Python 3.11+:

```bash
python tools/catalog.py
python tools/docs_links.py
python tools/html_navigation.py
python -m unittest discover -s tests -v
python tools/repo_audit.py .
```

These commands check catalog metadata and generated drift, repository-owned
Markdown destinations, local HTML links/media and Markdown section anchors, and the
full default regression suite. The HTML checker complements the Markdown checker;
it is not a complete GitHub renderer, external URL crawler or screen-reader audit.
These commands do not fetch external sources, certify accessibility or evaluate a
deployed production service.
The application tests open and close a short-lived loopback HTTP listener.
See [tool contracts](../tools/README.md) for the precise offline check boundaries.

When changing `catalog/resources.json`, regenerate deliberately, inspect the diff,
then rerun the check:

```bash
python tools/catalog.py --write
python tools/catalog.py
```

Do not alter a source-review date simply because the generator ran. The catalog
and the [small collection example](../examples/curated-starter/README.md) have
different schemas; each tool documents its own scope.

## 3. Prove the regression

Write the failing case against the old implementation first, then run it against
the correction. A duplicate JSON key is an instructive example: Python's default
decoder keeps the last value, so field validation alone cannot notice the lost one.
The collection example rejects duplicates while decoding, before validating fields.

A useful report states the command, code revision, environment, failure before the
change and result afterward. A partial local checkout must be called partial;
provider CI checks the actual repository tree. A static browser preview is useful
visual evidence but does not prove navigation over HTTP.

### Verify that a first-success input is actually shipped

A demo can work on the author's machine because an ignored or uncommitted
fixture is present. A clean-looking working tree is not proof that the
reader receives that file. For a checkout-based example, identify each
required script, sample input and configuration template. From the trusted
repository root, for a simple literal sample path, check:

```sh
git ls-files --error-unmatch -- examples/sample.txt
git cat-file -e HEAD:examples/sample.txt
```

The first command checks the index (including staged additions); the second
checks the committed object. Neither proves the file's contents are correct,
or that a distribution package includes it. Substitute the actual documented
paths; the sample path above is fictional.

For a stronger local test of a committed candidate, make a separate clone
of the trusted local repository into a **new disposable directory**:

```sh
git clone --no-local . ../first-success-review
git -C ../first-success-review checkout --detach FULL_COMMIT_SHA
git -C ../first-success-review rev-parse HEAD
git -C ../first-success-review status --short
```

Replace `FULL_COMMIT_SHA` with the reviewed, reachable commit and stop on
any command failure. Run the exact documented command from its specified
directory in this clone, with the stated prerequisites and authorized
network/environment access. Record the output, exit code and revision.
Do not reset or clean the author's working tree to obtain this evidence.
For submodules, LFS, generated files or separately installed packages, test
the actual documented retrieval or installation route instead; a local clone
does not exercise the public remote, package registry or release assets.

**Worked synthetic test (2026-12-06 UTC):** a temporary local Git repository
contained a README referring to `examples/sample.txt`, with that file
ignored by `.gitignore`. The author could read the text `three`.
Git 2.47.3 returned 1 for the index check and 128 for the missing committed
object; reading the file with Python 3.13.5 in the first disposable clone
returned 1. After removing the specific ignore rule and committing the
synthetic fixture, both presence checks returned 0 and the second clone's
Python read printed `three` with exit 0. No project data or credentials
were used. This is a local synthetic reproduction, not a BeautifulRepo
remote-clone or package-installation result.

Ship a deliberately small, non-sensitive fixture or document a reproducible
generation step. Do not force-add ignored credentials or personal data merely
to make a demo pass.

Primary Git references reviewed **2026-12-06 UTC**:
[git-ls-files](https://git-scm.com/docs/git-ls-files),
[git-cat-file](https://git-scm.com/docs/git-cat-file) and
[git-clone](https://git-scm.com/docs/git-clone).

### Verify a source archive separately from a clone

If the README offers a ZIP download as a first-success route, even a
committed demo input may be missing from the archive. Git's
`export-ignore` attribute can omit tracked files or whole directories.
GitHub generates its source snapshots with `git archive`; a clone and a
source download are different delivery routes.

For a trusted local repository, review its archive attributes (including
local overrides). From its root, replace the placeholder with the reviewed
commit and use a **new disposable output path**:

```sh
git archive --format=zip --output=../first-success-source.zip FULL_COMMIT_SHA
python -m zipfile -l ../first-success-source.zip
python -c 'import sys, zipfile; z = zipfile.ZipFile(sys.argv[1]); sys.exit(0 if "examples/sample.txt" in z.namelist() else 1)' ../first-success-source.zip
```

Stop on any command failure. Substitute each real required archive member
for the fictional sample path; the local command deliberately uses no
archive prefix. A GitHub-generated ZIP has a top-level directory, so inspect
its inventory before testing the exact member name. Presence is not content
or runtime evidence: inspect the trusted artifact, extract it into a fresh
directory and run the documented first-success command there if authorized.
Do not extract untrusted archives blindly.

**Worked synthetic test (2026-12-07):** with Git 2.47.3 and Python 3.13.5,
a temporary repository committed `examples/sample.txt` containing
`three` and an `examples/ export-ignore` rule. Both the committed-object
check and ZIP creation exited 0, but the member check exited 1.
After removing that specific attribute rule and committing the correction,
both Git commands still exited 0, the member check exited 0, and reading
the ZIP member returned the expected bytes (`three` plus newline).

The local ZIP was not downloaded from GitHub. Verify the actual advertised
artifact at its pinned revision as a separate step, including any release
asset or package built by a different process. Do not remove intentional
exclusions indiscriminately; align the shipped demo and documented route.
Archive exclusions are not a confidentiality boundary for committed data.

Primary references reviewed **2026-12-07**:
[git-archive](https://git-scm.com/docs/git-archive),
[gitattributes](https://git-scm.com/docs/gitattributes) and
[GitHub source archives](https://docs.github.com/en/repositories/working-with-files/using-files/downloading-source-code-archives).

### Verify executable entry points in a fresh checkout

A script may run on the author's machine even when the committed file mode
is not executable. If the README documents a direct POSIX invocation such
as `./demo.sh`, inspect the committed entry from the trusted repository root:

```sh
git ls-tree HEAD -- demo.sh
```

For this fictional script, require an entry with mode `100755` and type
`blob`, not `100644` (non-executable regular file), a symlink, or an empty
result. A successful command exit alone does not establish that the entry
exists. Replace the literal path with the documented script path.

If the script is intentionally executable, stage the mode correction and
inspect the staged change before committing through your normal workflow:

```sh
git update-index --chmod=+x -- demo.sh
git diff --cached --summary -- demo.sh
```

The staged correction does not change the current working-tree permissions.
After committing, repeat the tree inspection and run the exact documented
invocation in a fresh disposable POSIX clone, not the author's checkout.
For an interpreter-based invocation such as `sh demo.sh` or
`python demo.py`, an executable bit is not required merely to read the
script. Do not mark unrelated data files executable.

**Worked synthetic test (2026-12-13):** Git 2.47.3 and Python 3.13.5 on Linux.
A temporary repository with local `core.filemode=false` stored the script
as `100644` although the author's file was executable and printed `three`.
A fresh local clone produced mode 0644 and direct execution via Python
subprocess raised `PermissionError`. After staging the executable bit and
committing it, `git ls-tree` reported `100755` with the identical blob SHA;
a second fresh clone printed `three` with exit 0. No external repository
or credentials were used.

This verifies a local POSIX clone route only. Check the real advertised
distribution, interpreter, shebang, line endings and filesystem separately;
Windows execution and archive extraction may follow different rules.

Primary Git references reviewed **2026-12-13**:
[git-ls-tree](https://git-scm.com/docs/git-ls-tree) and
[git-update-index](https://git-scm.com/docs/git-update-index).

## 4. Review, integrate, and leave an accurate history

Review the actual diff, tests and current check results. Respect repository rules
and unresolved material findings. Keep unrelated polish in a follow-up rather than
continually enlarging a useful, already-correct change. Update reader-facing
navigation and the [changelog](../CHANGELOG.md) in the feature's own pull request,
under the matching `Unreleased` section (Added, Changed, Deprecated, Removed, Fixed
or Security).

Do not create a release, public support channel or response-time promise just to
make a checklist look complete. The [community guide](community-safety.md) explains
why such promises must match the project's actual capacity.

## 5. Keep pinned dependencies and published pins current

- **Actions used by CI** are pinned to full commit SHAs with a dated comment, for
  example `# v7.1.0 ref inspected 2026-10-29`. Dependabot (`.github/dependabot.yml`)
  proposes updates weekly for the `github-actions` ecosystem only. Before merging such
  a PR, look at the new release and refresh the inspected date by hand; Dependabot
  updates the SHA, not your review.
  Before accepting an Action update, verify its upstream release/commit and
  manually update `.github/action-pins.json` plus every matching workflow
  annotation. Run `python -I tools/action_pins.py --root .`: it detects a
  Dependabot SHA change without matching reviewed metadata, inconsistent
  annotations, new unreviewed actions and tag-only references. **Passing is
  consistency evidence, not an upstream authenticity check, CI result or
  security approval.** The checker never fetches GitHub.
- **Pins this repository publishes**, such as `drevendev/BeautifulRepo@<sha> # v0.2.0`
  in the adoption guide, are checked daily by `.github/workflows/pins.yml`: every
  tag must exist and point at the documented commit. Run it by hand from the Actions
  tab (`workflow_dispatch`) after tagging a release.
- **Source review dates** are checked by the same scheduled workflow:
  `tools/catalog.py --fail-on-warning` for catalog entries,
  `tools/review_dates.py --fail-on-warning` for guide sources, and
  `tools/repo_audit.py . --fail-on warning` for entry-point drift. A due recheck turns
  the run red. To clear it, re-read the source, update the claim if the source
  changed, and only then change the date. Never move a date just to make the run green.

### Confirm scheduled checks are actually running

Do not treat an absence of failure notifications as a freshness PASS. On GitHub,
notifications for scheduled workflows depend on the receiving account's settings;
the recipient can change when someone edits the cron expression or re-enables the
workflow. It is not necessarily the repository owner.

For this repository, open [Scheduled checks](https://github.com/drevendev/BeautifulRepo/actions/workflows/pins.yml).
The workflow declares a daily 06:37 UTC schedule and a manual dispatch. For another
repository, substitute its actual workflow and expected cadence.

1. Inspect the latest run triggered by `schedule` (not a pull request or manual
   dispatch). Record its run link, timestamp, commit and conclusion. Open both
   jobs to confirm the pin check and source-freshness checks actually completed.
2. If a scheduled run is missing, verify that the workflow exists on the default
   branch and is enabled. GitHub may delay or drop scheduled jobs under load,
   and can disable schedules in inactive public repositories after 60 days.
   A missing run is unknown freshness, not a successful check.
3. If a run failed, inspect the failing step and follow the source-review or
   pin-repair procedure above. If recovery is authorized, a manual dispatch can
   establish a new observed result; it does not prove that the schedule works.
4. Agree who checks run history and receives failure notifications during a
   maintainer handoff. Do not change settings or send a test notification without
   permission. Record the next planned review rather than promising delivery.

For example, a fictional daily check last succeeded three days ago, and no later
scheduled run exists. Its latest known scheduled result is three days old; today's
freshness is unverified even if a manual run passed yesterday. Investigate the
missing schedule separately from the contents of the last report.

GitHub's [schedule trigger reference](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)
and [workflow notification guidance](https://docs.github.com/en/actions/concepts/workflows-and-actions/notifications-for-workflow-runs)
were reviewed **2026-12-05 UTC**. This is a manual evidence recipe, not a new
workflow gate, delivery guarantee or change to notification settings.

## 6. Cut a release

A release needs the owner's decision; nothing here creates one on a schedule.

1. In a pull request, rename `## [Unreleased]` in the changelog to the new version
   and date, bump `version` in `plugin.json` and `.claude-plugin/plugin.json`, and
   merge it once the required checks pass.
2. Wait for the `Quality checks` run on that `master` commit to finish green. Then
   tag exactly that commit and push the tag:

   ```bash
   git tag vX.Y.Z <commit-sha>
   git push origin vX.Y.Z
   ```

   The tag ruleset blocks moving or deleting `v*` tags, so check the SHA before you
   push.
3. `.github/workflows/release.yml` checks that the commit is on `master` and that
   every required check named by the `master` ruleset passed on it. It then opens a
   **draft** release from the
   [release-note template](../templates/RELEASE_NOTES.template.md) with the tag,
   SHA, previous tag, compare link and CI run filled in. If a check had not finished,
   re-run the workflow from the Actions tab once it passes.
4. Replace every remaining `{{...}}` placeholder in the draft with verified facts,
   then publish it.
5. Run `pins.yml` by hand, move the adoption guide's pin to the new commit in a
   follow-up pull request, and start the next `-dev` version.

## Sources and boundaries

Reviewed **2026-10-17**:

- [Open Source Guides: best practices](https://opensource.guide/best-practices/)
  supports documented contribution rules and repeatable tests.
- [Python JSON decoding](https://docs.python.org/3.13/library/json.html#repeated-names-within-an-object)
  documents repeated-key behavior and `object_pairs_hook`.

Commands above are this repository's workflow, not a required standard for other
projects. Use the [contributor guide](../CONTRIBUTING.md) for the actual submission route.
