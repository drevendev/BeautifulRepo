# Release notes that help users upgrade

A release note is a **user-facing explanation of one shipped state**: what changed,
who is affected, whether action is required, and where to verify the details.
It is not a pasted list of commits, internal tickets, or pull request titles.

**Execution boundary:** the provider queries, asset retrieval and upgrade tests
in this guide are maintainer procedures requiring separate authorization for
network access and any execution. The offline `draft-release-notes` skill uses
this guide as writing guidance only; it must not run those procedures. Without
supplied evidence, report publication, download and upgrade checks as
**Not verified**, rather than trying to obtain that evidence online.

## Do not confuse the artifacts

- A **Git tag** identifies a commit in the repository history.
- A **GitHub Release** is a separately published record attached to a tag, which may
  have human-readable notes and downloadable assets.
- A **CHANGELOG** is durable project history; it need not imply a release exists.

The tag date and the release publication date can differ. Never infer that
downloadable software exists from a tag or a draft note alone.

## Real correction: a development version was linked as a published release

On **2026-11-04**, [HungryCrab PR #614](https://github.com/drevendev/HungryCrab/pull/614)
corrected a concrete release-status error without publishing software.
The [before README at `e689500`](https://github.com/drevendev/HungryCrab/blob/e68950088924e0883324ed30bf20ea7e5f1d0bb2/README.md)
linked the words **Status: 0.6.10** to the version-specific GitHub Release
URL. The PR records that **both** the `v0.6.10` Git ref and the version's
GitHub Release returned 404 *when checked that day*. That dated observation
must not be presented as their current state.

The [merged after README at `4b94ff3`](https://github.com/drevendev/HungryCrab/blob/4b94ff30199a4a25a2cab0aed4cdf6bcf2247b2c/README.md)
instead links **latest published release** to
[`/releases/latest`](https://github.com/drevendev/HungryCrab/releases/latest)
and separately describes the 0.6.10 maintenance work. The single-file
[reviewable diff](https://github.com/drevendev/HungryCrab/pull/614/files)
changes the **claim and destination**, not the software or release state.

**Apply the distinction to your own README:**

1. For a **specific published version**, check its tag *and* its GitHub
   Release. A tag, merged patch or changelog entry alone is insufficient.
   With an authenticated GitHub CLI, the following read-only requests inspect
   two different provider resources (replace the placeholders):

   ```sh
   gh api repos/OWNER/REPO/git/ref/tags/vX.Y.Z
   gh api repos/OWNER/REPO/releases/tags/vX.Y.Z
   ```

   Capture the date, HTTP result and actual returned identifiers. A failure
   to query is **unknown**, not evidence that publication occurred.
2. For a **moving pointer to the currently published release**, use
   `/releases/latest` with a label such as "latest published release".
   It can change when a new release is published; **do not** use it as an
   immutable receipt for which version was available on a historical date.
3. If maintenance for a future version is merged but not published, call it
   *maintenance work*, *unreleased* or *planned* as supported by evidence.
   Never quietly equate it with an installable release.

This is a revision-pinned **documentation comparison**, not a fresh
publication check, new BeautifulRepo release, tested upgrade or full
before/after onboarding study. GitHub's official
[release-link guidance](https://docs.github.com/en/repositories/releasing-projects-on-github/linking-to-releases)
and [release API](https://docs.github.com/en/rest/releases/releases)
were consulted **2026-11-14**; provider state must be rechecked for any
current release claim.

## Verify a download link, not just a release page

Choose the destination to match the reader's intent:

- **Current full release:** use `/releases/latest` for a moving pointer.
  Drafts and prereleases are not eligible for GitHub's Latest designation,
  and maintainers can control that designation. Do not infer the destination
  from tag sorting, commit dates or the highest version number.
- **Opt-in preview:** link the specific published prerelease and label it
  as a preview. Do not send readers looking for a stable build there.
- **Reproduce a particular version:** link its version-specific release and
  record the resolved tag's commit. Neither the Latest pointer nor an
  unverified tag name is an immutable record of the artifact bytes.
- **Direct binary download:** link an actual uploaded asset. GitHub supports
  `/releases/latest/download/asset-name.zip`, but the named asset must exist
  on the release selected by Latest. An automatically generated source archive
  is not evidence that a runnable binary was uploaded.

### Read-only release metadata preflight

With GitHub CLI installed and suitable read access, replace `OWNER/REPO`
and inspect the result before adding a moving download link:

```sh
gh api repos/OWNER/REPO/releases/latest --jq '{tag_name, draft, prerelease, published_at, html_url, assets: [.assets[] | {name, state, size, digest, browser_download_url}]}'
```

Record the date, selected tag and actual asset name. For a pinned version,
substitute `repos/OWNER/REPO/releases/tags/vX.Y.Z` in the same command.
Check the tag ref separately as above; an annotated tag may require dereferencing
to obtain its commit. If the response is inaccessible or fails, stop and mark
the link unverified. If the intended asset is missing or not uploaded, link to
the release notes instead of inventing a filename. For private repositories,
keep metadata and download URLs within the authorized audience.

**Fictional example (not a live release):** a project publishes v1.4.0 with
`tool-linux.zip`, and v1.5.0-rc.1 with `tool-preview.zip`. If Latest selects
v1.4.0, a link to `releases/latest/download/tool-preview.zip` cannot select
the preview asset. Provide a separately labelled version-specific preview link.
If the next full release renames its Linux asset, recheck the moving download
link before claiming it still works.

A metadata response is not a successful download or install. Separately
retrieve the intended asset in a disposable environment, compare its bytes
with a trusted checksum or available digest, and test the documented first
command on the stated platform before claiming that route works. A matching
digest alone does not establish safety, provenance or runtime compatibility.

Sources reviewed **2026-12-02**:
[GitHub release API](https://docs.github.com/en/rest/releases/releases),
[release link syntax](https://docs.github.com/en/repositories/releasing-projects-on-github/linking-to-releases)
and [release asset API](https://docs.github.com/en/rest/releases/assets).
The commands above are a source-reviewed recipe, not an observed download,
installation or publication by BeautifulRepo.

## Compare the two shipped snapshots, not just their common ancestor

Maintenance branches can diverge: a patch shipped to an older supported
version might never have reached the newer release branch. A pull request's
merge-base comparison is therefore not always the comparison a user needs
when upgrading between two releases.

For an authorized maintainer using an already populated, trusted local Git
checkout, resolve the two version tags to commit objects first. Replace the
example tag names with the actual versions; compare the resulting full
object IDs with current remote evidence using the
[Action pin verification recipe](https://github.com/drevendev/BeautifulRepo/blob/master/guides/adopting-the-checks.md).

```sh
git --no-replace-objects rev-parse --verify 'refs/tags/v1.0.0^{commit}'
git --no-replace-objects rev-parse --verify 'refs/tags/v2.0.0^{commit}'
```

A missing tag, non-commit target, failed query or unexpected ID means stop.
Do not substitute a similarly named branch, a tag-object ID or the current
HEAD. Once both are verified, replace `OLD_SHA` and `NEW_SHA` below with the
two full commit IDs. These commands do not change the checkout.

```sh
git --no-replace-objects diff --no-ext-diff --no-textconv --name-status OLD_SHA NEW_SHA --
git --no-replace-objects diff --no-ext-diff --no-textconv OLD_SHA NEW_SHA --
```

The first command provides a file inventory; the second compares the actual
two snapshots. Do not substitute `OLD_SHA...NEW_SHA`: for `git diff` that
starts at a common ancestor, not necessarily the old release. Inspect relevant
configuration, CLI flags and data formats; a diff alone does not establish
whether a change is breaking or whether an upgrade works.

**Synthetic example, not real releases:** a shared base contains
`mode=default`. The old release branch changes this to `mode=legacy`;
the new release branch independently changes it to `mode=modern`.
An endpoint diff shows legacy → modern, whereas the three-dot diff shows
default → modern. A migration note based on the latter can miss the
configuration that existing users actually have.

This distinction, lightweight and annotated commit tags, rejection of a
non-commit tag, and rejection of a branch-only name were checked in a
disposable local repository with Git 2.47.3 on **2026-12-06 UTC**.
See the official [git rev-parse](https://git-scm.com/docs/git-rev-parse)
and [git diff](https://git-scm.com/docs/git-diff) manuals (reviewed the same
day). The comparison ignores replacement refs and disables external diff
and text-conversion helpers, but it is not a sandbox, signature check,
publication check or upgrade test. Do not run these maintainer commands
as part of the offline drafting skill.

## Check whether a historical change survives in the draft

A commit inventory can include a feature that was reverted before the selected
head. A merge can also appear to have no patch in the default combined view,
even when it brought a reader-visible change into the first-parent branch.
Do not count commit subjects or merge titles as separate shipped features.

For an already verified local checkout and full base/head commit IDs, inspect
both the individual evidence and the net snapshot change. For a merge, replace
`MERGE_SHA` with its exact commit ID; first-parent output describes integration
relative to that parent, not the independent contribution of every parent.

```sh
git --no-replace-objects --no-lazy-fetch show --diff-merges=first-parent --no-ext-diff --no-textconv MERGE_SHA
git --no-replace-objects --no-lazy-fetch diff --no-ext-diff --no-textconv BASE_SHA HEAD_SHA --
```

**Synthetic example (not a release):** a feature branch adds preview mode,
reverts it, then adds `help.txt`. The main branch adds `main.txt` and merges
that branch. The history contains both preview-mode commits; the net diff
contains only `help.txt` and `main.txt`. The default merge view lists no
changed files, while the first-parent merge view lists `help.txt`. Describe
the surviving help change once; do not announce preview mode. A net diff
alone does not prove runtime behavior or that a historical change is irrelevant
(for example, a migration may have lasting effects).

For an initial draft explicitly including the root commit, inspect that
commit separately: comparing its tree to HEAD omits its initial contents.
If the required object or diff is unavailable, mark the claim unverified.

The synthetic merge/revert scenario and file-name outputs above were checked
with Git 2.47.3 on **2026-12-17 UTC**. See [git show](https://git-scm.com/docs/git-show)
and [git diff](https://git-scm.com/docs/git-diff), reviewed the same day.
These local commands are not a sandbox, an upgrade test or publication evidence.
Use them only within the authorized local inspection boundary.

## Write for the person upgrading

Start with the result and the affected audience. A useful note answers:

1. What behavior changed, and who will notice it?
2. Is an upgrade step needed? Provide a command or precise configuration change.
3. Which incompatibilities and limitations remain?
4. Which tag, previous release, and comparison establish the exact scope?
5. Which checks and platforms were actually verified?

Use headings such as **Breaking changes**, **Added**, **Changed**, **Fixed**, and
**Known issues** when they improve scanning. Leave out empty ceremonial sections.

## Before and after: a fictional CLI release

**Weak:** “0.4.0: merged #42, #43; refactored parsing and fixed CSV.”

**Better, illustrative only (not a real release):**

> **ExampleCLI 0.4.0 — clearer CSV reports.**
>
> **Upgrade action:** rename `--csv-output` to `--output` in automation scripts.
> The old option is no longer accepted.
>
> **Fixed:** malformed CSV now produces exit code 1 and a plain stderr error.
>
> **Known limitation:** PowerShell behavior has not been verified.
>
> **Evidence before publishing:** add the real tag and target commit, the exact
> previous-tag comparison, relevant PRs, and actual test results.

The second example explains impact and an action instead of treating engineering
activity as the product. Its evidence remains visibly unverified.

## Announce the same change without launch filler

These two **illustrative announcements** use the same fictional ExampleCLI 0.4.0
facts as the release note above. They do not describe a real release,
a downloadable package, or tests performed by BeautifulRepo.

**Weak announcement:**

> Exciting ExampleCLI 0.4.0 update! `--csv-output` was renamed to `--output`
> and the old option is no longer accepted. Malformed CSV now exits with code 1.
> PowerShell behavior has not been verified. Enjoy these amazing improvements!

**Useful announcement:**

> **ExampleCLI 0.4.0 (fictional): update your CSV option.**
> If a script uses `--csv-output`, replace it with `--output` before upgrading;
> the old option is no longer accepted. Malformed CSV now exits with code 1,
> so scripts can handle that failure explicitly. PowerShell behavior has not
> been verified.

The facts did not change; the wording and reader path did:

- **Claim:** replace "amazing improvements" with the specific option rename and
  CSV error behavior. Neither superlatives nor an invented success metric prove value.
- **Evidence:** keep the unverified PowerShell limitation and the fictional status
  visible. Before a *real* announcement, link the tag, diff and actual test evidence.
  This example provides none of those artifacts.
- **Reader impact:** tell maintainers which flag to replace and what exit code
  to handle instead of asking them to "enjoy" an unspecified improvement.

A short announcement can prioritize the next action; the release note should
carry the detailed migration, known limitations and verification references.

## Two layouts using a real merged change

The [evidence-bound release presentation](https://github.com/drevendev/BeautifulRepo/blob/master/examples/release-presentation/README.md)
compares a short **Unreleased changelog entry** with a more explanatory
**unpublished release-note draft**. Both reuse the *same real* Markdown link
checker change, pinned merge commit and PR-head CI evidence; neither implies
a new tag, downloadable artifact or published release. The example shows how
reader priority, not an invented version number, determines the layout.

## Generated notes are a starting inventory

GitHub-generated notes can list merged pull requests, contributors and comparisons.
A `.github/release.yml` file can categorize changes by labels. These tools help
collect facts but cannot reliably decide user impact: **review the generated list**
and remove internal-only noise. Keep a Changelog 2.0 likewise cautions that a
commit message and a reader-facing changelog entry serve different audiences.

Do not make a changelog entry mandatory on every tiny PR merely to satisfy a CI
check. That turns a useful communication artifact into low-signal bookkeeping.

## Publication checklist

- [ ] Resolve the actual tag, target commit, preceding version and diff.
- [ ] Verify version name, affected platforms and prerequisite versions.
- [ ] Confirm that stated downloads and install commands really exist.
- [ ] Test the upgrade path on the platforms you claim to support.
- [ ] Link migrations and caveats rather than burying them in vague prose.
- [ ] Review generated notes manually; verify links and render formatting.
- [ ] Keep drafts clearly identified; publishing a release is a separate action.

Start from the [release-note template](../templates/RELEASE_NOTES.template.md).
Do not invent version numbers, performance gains, test results or asset verification.

## Sources and limits

Reviewed **2026-10-09**:

- [GitHub — About releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases)
- [GitHub — Automatically generated release notes](https://docs.github.com/en/repositories/releasing-projects-on-github/automatically-generated-release-notes)
- [GitHub — Managing releases](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository)
- [Keep a Changelog 2.0](https://keepachangelog.com/en/2.0.0/)

This guide is writing advice, not a release tool. No release, tag, artifact
verification or deployment is performed by following it. BeautifulRepo's own
tagged versions are listed on its [Releases page](https://github.com/drevendev/BeautifulRepo/releases).
