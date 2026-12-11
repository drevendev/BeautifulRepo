# Run BeautifulRepo's checks in your repository

BeautifulRepo's offline checks are published as a GitHub Action
([`action.yml`](../action.yml)). A repository can run them on every pull request
without copying the tools. The action runs the same scripts this repository uses
on itself:

| Check | Tool | Fails when |
| --- | --- | --- |
| `audit` | [`repo_audit.py`](repository-audit.md) | A README, license or contribution finding reaches `audit-fail-on` (default: errors only, such as a missing README). |
| `docs-links` | [`docs_links.py`](../tools/README.md#relative-documentation-link-checker) | A relative Markdown link or image in a repository-owned file points to a missing path or escapes the repository. |
| `html-navigation` | [`html_navigation.py`](../tools/README.md#html-navigation-and-fragment-checker) | A supported local destination in Markdown source (including embedded raw HTML) does not resolve, or a supported Markdown section fragment is missing. |

None of them fetches external URLs, executes your project, renders GitHub
Markdown completely or certifies accessibility. A green run means the selected checks completed without a threshold-reaching
failure; advisory findings and excluded sources may remain. It does not mean
the documentation is good.

### What the HTML navigation check actually covers

The input is repository-owned Markdown, not a crawl of standalone HTML pages.
For example, suppose `README.md` contains the following links and both
destination files exist, but neither contains a section named `missing`:

- `[Guide](guide.md#missing)`: the checker reports a missing Markdown section.
- `[Site](site.html#missing)`: the checker checks the local file path, not
  the HTML fragment. It does not report a missing section in this case.
- A broken link written inside `site.html` itself is not scanned.

The same boundaries apply to the pinned v0.2.0 Action below and the current
development source for these examples. The newer source also checks fragments
in `.markdown` targets; v0.2.0 checks fragments in `.md` targets only.
See the [detailed checker contract](../tools/README.md#html-navigation-and-fragment-checker)
for supported attributes and limitations in the current source.
For a GitHub Pages site or other standalone HTML output, separately check
the generated pages, their anchors and the deployed reader experience.

## Add it to a workflow

The action needs Python 3.11 or newer on `PATH` and makes no network requests of
its own. With your branch name in place of `main`:

```yaml
name: Documentation checks
on:
  pull_request:
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  beautifulrepo:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - uses: actions/setup-python@5fda3b95a4ea91299a34e894583c3862153e4b97 # v7.0.0
        with:
          python-version: '3.12'
      - uses: drevendev/BeautifulRepo@4f06f26ccef6e8b28d77c71633482b7a1a68518a # v0.2.0
        with:
          exclude: |
            vendor
```

The example pins [`v0.2.0`](https://github.com/drevendev/BeautifulRepo/releases/tag/v0.2.0)
by its full commit SHA, with the tag kept as a comment. Pin a SHA rather than a
branch or a tag: a tag can be moved and a branch changes under you, while the
tools that check your pull requests should change only when you update the pin.
Each [release](https://github.com/drevendev/BeautifulRepo/releases) names its
commit. Before copying a pin, ask the remote for both the tag ref and its
peeled object (the object reached through an annotated tag):

```bash
git ls-remote --exit-code https://github.com/drevendev/BeautifulRepo refs/tags/v0.2.0 'refs/tags/v0.2.0^{}'
```

- A lightweight tag pointing at a commit normally returns one row. Compare its
  SHA with the reviewed Action pin above.
- An annotated tag normally returns two rows. The plain ref identifies the
  tag object; compare the SHA on the `^{}` row instead, not the tag-object SHA.
- Exit status 2 means no matching ref was found. Other command failures or a
  mismatched SHA also mean stop: do not copy a replacement pin automatically.

For an already fetched, trusted checkout, confirm that the tag resolves to a
**commit** (not a tree or blob):

```bash
git rev-parse --verify 'refs/tags/v0.2.0^{commit}'
```

The local command must succeed and print the reviewed full SHA. Local tags
can be stale; compare against the remote result as well. This establishes
object identity, not signature validity, publisher trust or successful CI.
See [git ls-remote](https://git-scm.com/docs/git-ls-remote) and
[git rev-parse](https://git-scm.com/docs/git-rev-parse) (reviewed 2026-12-03).

Each check also runs on Ubuntu and Windows runners in BeautifulRepo's own CI.
macOS runners are not tested.

**Released-pin safety boundary (checked 2026-11-15):** the exact
`v0.2.0` Action commit above **predates** the hard-link input checks later
added to the standalone entry-point audit
([PR #381](https://github.com/drevendev/BeautifulRepo/pull/381)) and
Markdown/HTML link scanners
([PR #382](https://github.com/drevendev/BeautifulRepo/pull/382)).
At the `v0.2.0` commit, the three checker sources do not contain the
`st_nlink` check used by those later fixes. A PASS using this pinned Action
**does not test or include the later hard-link protections**. Treat untrusted
PR checkouts and hard-linked external file aliases as a separate risk; the
workflow is **not a filesystem sandbox**. Newer `master` contains the
fixes but is mutable and not an equivalent released Action pin. Review and
pin a later exact commit separately before depending on newer behavior.
Even the later guards do not establish protection against hostile concurrent
filesystem changes.


## Check the fork-PR trust boundary

The copyable workflow above uses **`pull_request`**, a read-only
`GITHUB_TOKEN` (`contents: read`), and `persist-credentials: false` in
checkout. These settings are deliberate: a documentation check does not need
to publish a release, modify issues, access secrets or push code.
The BeautifulRepo action runs its own checked-in Python tools against the
selected checkout; it does **not** execute the target repository's build,
install scripts or tests. Reading untrusted documentation still has risks.
Neither this workflow nor its static checks constitute a security sandbox.

**Do not switch this recipe to `pull_request_target` merely to handle fork
PRs.** That event runs with the base repository's privileged context.
Checking out fork-controlled code there and then executing its build scripts,
installation hooks or downloaded artifacts can expose secrets and write tokens.
For this read-only documentation check, `pull_request` is the appropriate
event. A privileged `workflow_run` follow-up can likewise be dangerous if it
executes artifacts originating from untrusted PRs.

Before adopting or changing the example, review the following:

1. **Trigger:** keep the documentation check on `pull_request`, rather than a
   privileged event. A separate trusted-branch `push` trigger is fine.
2. **Permissions:** keep `permissions: contents: read` explicit and checkout
   `persist-credentials: false`. Review job-level overrides and new actions
   before adding any access to secrets or write capabilities.
3. **Execution:** don't add the target's `pip install -e .`, `npm install`,
   Makefile or test scripts to this documentation-only job. Review and pin
   third-party actions to immutable commits, or use a reviewed workflow
   dependency lockfile where supported. A version comment beside a SHA is
   not itself the executed identity.
4. **Outputs:** names and snippets from a scanned private repository may
   appear in CI logs. Do not automatically post reports to public issues,
   comments or external services without reviewing their contents.
5. **Proof:** try a disposable PR with one broken and one repaired local link.
   Inspect the checkout ref, job result and token/runner configuration rather
   than treating a badge as a complete security or functionality test.

This repository's [Quality workflow](../.github/workflows/quality.yml) uses
the same basic read-only PR configuration. The source-contract regression
test guards only selected YAML/documentation properties; it cannot establish
the effective isolation of an adopter's runner, actions, organization policy
or private data. Self-hosted runners and privileged follow-up workflows
require a separate threat review.

**Primary sources checked 2026-11-10:**
[GitHub Actions secure use](https://docs.github.com/en/actions/reference/security/secure-use),
[secure use of `pull_request_target`](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target),
[`GITHUB_TOKEN` concepts](https://docs.github.com/en/actions/concepts/security/github_token),
and [workflow permissions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax).

## Inputs

| Input | Default | Meaning |
| --- | --- | --- |
| `path` | `.` | Directory to check, relative to the workspace. |
| `checks` | `audit docs-links html-navigation` | Subset to run, separated by spaces or one name per line. An unknown name, or an empty list, fails the step instead of being skipped silently. |
| `audit-fail-on` | `error` | `error`, `warning` or `never`. Findings are printed either way. Any other value fails the step, even when `audit` is not selected. |
| `audit-profile` | `public` | Explicit `public`, `internal` or `private`. Alters missing-license guidance and owner/contact observations; invalid values fail even when audit is not selected. This input is **Unreleased**, not supported by the v0.2.0 pin above. |
| `exclude` | empty | One glob per line, relative to `path`, for Markdown sources the link checks skip, such as `vendor`, `third_party` or `docs/archive/*.md`. |

`.git` and `node_modules` directories are always skipped. Their Markdown belongs
to Git and to installed packages, not to your repository. An excluded file is
not scanned, but a link **to** it from a scanned file is still checked.

## Choose a root for monorepos and shared documentation

The `path` input changes the root for **all** selected checks, not just
the directory containing Markdown sources. Use the checkout root when
packages share a license, contributor guide, screenshots or documentation.

For example, consider this fictional checkout:

```text
README.md
LICENSE
docs/setup.md
packages/widget/README.md
packages/widget/vendor/README.md
```

The widget README contains the Markdown destination
`../../docs/setup.md`. Both files exist, but the result depends on the
chosen root:

- With `path: .`, the shared document is inside the scanned root.
- With `path: packages/widget`, the destination escapes that root. The
  link check reports it even though it exists elsewhere in the checkout.
  The entry-point audit also looks for its own root-level reader surfaces;
  it does not inherit the monorepo's license or contribution guide.

For shared documentation, keep the full checkout as the root and exclude
only sources you do not maintain. Replace the BeautifulRepo step in the
workflow above with:

```yaml
- uses: drevendev/BeautifulRepo@4f06f26ccef6e8b28d77c71633482b7a1a68518a # v0.2.0
  with:
    path: .
    checks: audit docs-links html-navigation
    exclude: |
      packages/widget/vendor
```

For a genuinely self-contained package, a separate step can instead use
`path: packages/widget`, with `exclude: vendor` (relative to that root).
Do not use the narrower step as a replacement for full-repository checks
if shared destinations must remain valid. Excluding a source also does
not exempt links to it from other scanned files.

These are scope choices, not a way to sandbox an untrusted checkout.
The example follows source inspection of the pinned v0.2.0 Action and
the current development checkers; it is not an observed hosted monorepo
workflow run.

## Get independent results from all three checks

Selecting three checks in one Action invocation does not guarantee three
executed checks. In both the pinned v0.2.0 Action and the current source,
the composite steps are ordered audit, Markdown links, then HTML navigation.
Their selection expressions retain GitHub's default success condition.
If the audit fails, the later link steps are skipped; if Markdown links
fail, HTML navigation is skipped. A skipped check is not a pass.

For example, a checkout without a README can fail the entry-point audit
before a broken link in another Markdown file is examined. Inspect the
individual step logs rather than counting selected checks as completed.

If you need independent results on the same pull request, replace the
`jobs:` block of the introductory workflow with this matrix. Keep its
existing read-only permissions and triggers:

```yaml
jobs:
  beautifulrepo:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    strategy:
      fail-fast: false
      matrix:
        check: [audit, docs-links, html-navigation]
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - uses: actions/setup-python@5fda3b95a4ea91299a34e894583c3862153e4b97 # v7.0.0
        with:
          python-version: '3.12'
      - uses: drevendev/BeautifulRepo@4f06f26ccef6e8b28d77c71633482b7a1a68518a # v0.2.0
        with:
          checks: ${{ matrix.check }}
          exclude: |
            vendor
```

Each matrix job checks out the same workflow revision and runs just one
checker. Disabling matrix fail-fast prevents a failed checker from
automatically cancelling its siblings; setup failures, manual cancellation
and runner availability can still prevent a result. The audit keeps its
default error threshold. Do not use `audit-fail-on: never` or
`continue-on-error` merely to make all findings appear in a green run.

This alternative uses three jobs rather than one, with separate setup costs
and potentially different required-check names. If checks are already
required, inspect the actual names and coordinate any protection update
with an authorized maintainer before replacing the old job. Do not remove
a required check to get a PR through. For a one-time diagnosis, the three
independent local commands in [Without GitHub Actions](#without-github-actions)
avoid changing workflow configuration.

Source-inspected recipe, not an observed hosted matrix run. See GitHub's
[status-check expressions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions#status-check-functions),
[composite action metadata](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax)
and [matrix fail-fast](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idstrategyfail-fast)
(reviewed 2026-12-04).

## Private and enterprise repositories

**Check the plan before requiring CI:** branch protection and repository
rulesets for **private** GitHub.com repositories require Pro, Team or
Enterprise Cloud; they are not available for private repositories on Free.
The [plan-aware guide](private-repositories.md) lists sources and
alternatives. You can still run these checks on a private checkout without
making the job required. Organization action policy and hosted-minute
billing are separate decisions.

For an internal project's **reader-facing README**, start with the
[internal README template](../templates/INTERNAL_README.template.md) and compare it
with a [filled, fictional example](../examples/internal-repository/README.md).
It covers verified owners and contacts, access, private dependencies, relative
runbooks, data classification and approved usage terms instead of assuming an
open-source license. The fixture is offline, not a deployed company service.

These source checks can inspect a private checkout without uploading its files.
The **Python check scripts** read local paths; they do not fetch external URLs
or call a model provider. The Actions runner, checkout step, action retrieval,
and any interpreter installation are separate infrastructure that **can**
require network access. Review those dependencies and any uploaded workflow
logs before calling a workflow air-gapped or confidential.

### Policy and cost on GitHub.com

- Ask an organization or enterprise owner to permit the public action if
  external actions are restricted. A narrow allow-list entry for this release
  is `drevendev/BeautifulRepo@4f06f26ccef6e8b28d77c71633482b7a1a68518a`.
  This is compatible with **Require actions to be pinned to a full-length
  commit SHA**. The workflow's checkout/setup-python actions also require
  permission and full SHAs when that policy is enabled.
- For private repositories, check the account's Actions billing and included
  minutes. The example above uses an Ubuntu runner and
  `timeout-minutes: 5` to bound each job's duration; it does not
  promise a free run or a five-minute total queue time. Windows and macOS
  hosted runners typically cost more than Linux. No paid runner is required by
  these Python scripts.
- Use minimum `contents: read` permissions. Avoid uploading private
  audit JSON, source snapshots or runner logs to public issues.

### Internal mirror or restricted runner

An organization can mirror this action while keeping the original Git commit
history. For the v0.2.0 commit, the following reference works **only if that
same commit object exists in the mirror**:

```yaml
- uses: YOUR-ORG/BeautifulRepo-mirror@4f06f26ccef6e8b28d77c71633482b7a1a68518a
```

Check the commit in **both** fetched checkouts before updating the workflow:

```bash
git -C BeautifulRepo rev-parse 4f06f26ccef6e8b28d77c71633482b7a1a68518a^{commit}
git -C BeautifulRepo-mirror rev-parse 4f06f26ccef6e8b28d77c71633482b7a1a68518a^{commit}
```

Both must print the same full SHA. A source-file copy or a new history is
**not** a byte-identical mirror and cannot honestly use that pin. Ensure the
commit is reachable to your runner under the mirror's access rules. Mirror
updates must be deliberate, reviewed changes, not silent tracking of master.

A self-hosted runner requires **Bash and Python 3.11+ on PATH** for this
composite action; the runner must also reach its configured GitHub Actions
service. The action does not install Python for you. Treat self-hosted
runners handling untrusted pull requests as a separate security risk.

### Enterprise Server and GHE.com (not tested)

- **GitHub Enterprise Server:** public GitHub.com actions are not directly
  available by default. Administrators can enable GitHub Connect with the
  requisite outbound access or use `actions-sync` to copy selected
  public actions, then follow the local instance's action policy. Server
  workflows use self-hosted runners. Check the installed GHES version and
  the administrator's policy; **BeautifulRepo has not been run on GHES**.
- **GitHub Enterprise Cloud with data residency (GHE.com):** GitHub Marketplace
  browsing/installation is unavailable, although actions may still be
  installed from source. Some GitHub.com-targeting actions do not work, and
  external-action namespace retirement can affect mirror names. Verify
  resolution, permissions and matching commits before adopting an action.
  **BeautifulRepo has not been run on GHE.com**.

### Without GitHub Actions

From a reviewed BeautifulRepo checkout with Python 3.11+, run all three
checks against a local target. No Action, Marketplace or hosted runner is
needed:

```bash
python -I tools/repo_audit.py ../private-repo --profile private
python -I tools/docs_links.py --root ../private-repo
python -I tools/html_navigation.py --root ../private-repo
```

The `--profile private` option is available in the **Unreleased** source after
issue #75; the pinned v0.2.0 Action example above predates the option. Do not
pass `audit-profile` to that pinned Action until you move deliberately to a
reviewed commit or a future release that includes it. Neither the option nor
the static checks inspect organization settings or discover visibility.

The repository's `tests/test_offline_contract.py` guards against direct
network/process-library imports in `tools/*.py` and direct
`curl`, `wget` or `gh` mentions inside the Action's shell
blocks. This is deliberately **static**: it is not a sandbox, firewall,
dependency audit or proof about dynamic imports, caller workflows or the
runner's network. Do not execute an untrusted repository's code as part of
this check.

## Choose an audit threshold before requiring the job

A successful job is not the same as an empty report. The entry-point audit
prints all findings regardless of the selected failure threshold. Decide
which findings should stop a pull request before making the job required.

The following examples use the public-profile behavior of the
[exact v0.2.0 audit implementation](https://github.com/drevendev/BeautifulRepo/blob/4f06f26ccef6e8b28d77c71633482b7a1a68518a/tools/repo_audit.py).
They describe expected exit codes for completed audits with isolated
findings, not captured CI logs.

| Isolated finding in an otherwise valid target | `error` (default) | `warning` | `never` |
| --- | ---: | ---: | ---: |
| Missing README (error) | 1 | 1 | 0 |
| Missing public license file (warning) | 0 | 1 | 0 |
| Missing contribution guide (info) | 0 | 0 | 0 |

An invalid target or incomplete inventory can still produce exit 2 with
any threshold. The threshold is passed only to the entry-point audit:
neither `docs-links` nor `html-navigation` becomes advisory when you select
`never`. A successful audit can therefore coexist with failed link checks,
or with findings that still need editorial review.

### A staged adoption example (fictional)

A small public library has a README and working links but lacks a license
file and a contribution guide. Start with `audit-fail-on: error` and keep
both link checks selected. This permits the team to review the warning and
informational finding while still failing on a missing README or broken
local destinations. The team must confirm its actual licensing intent before
adding a license; a green check does not grant rights.

Once the license decision is made and the report reviewed, the maintainer
can deliberately tighten the audit policy to `warning` if warnings are
within the team's agreed merge-blocking scope. A contribution-guide info
finding remains advisory. Test the new policy in a disposable checkout:
remove the README, then restore it; introduce a broken local Markdown
destination, then repair it. Record the separate step outcomes, including
any skipped checks, rather than expecting three completed steps after a
failure. Use the independent matrix above when all three outcomes matter.

Keep a short adoption record beside the workflow or in its review:

- Exact BeautifulRepo commit, tested target commit, root and exclusions.
- Selected check names, audit threshold and any unresolved findings with
  their rule IDs and a reasoned follow-up.
- Observed step outcomes for healthy, broken and repaired fixtures; distinguish
  skipped checks and incomplete inventory from successful checks.

If this replaces an existing required job, coordinate the policy change
with the authorized maintainer. Do not silently relax the threshold to
merge a failing PR. The examples describe source behavior at v0.2.0 and
the development audit inspected on 2026-12-11, not a hosted adoption trial.

## Roll it out without a red wall

1. **Run it locally first.** From a BeautifulRepo checkout:

   ```bash
   python tools/repo_audit.py ../your-repository
   python tools/docs_links.py --root ../your-repository --exclude vendor
   python tools/html_navigation.py --root ../your-repository --exclude vendor
   ```

2. **Decide what is repository-owned.** Exclude vendored, generated or archived
   documentation that you will not maintain. Fix the rest.
3. **Add the workflow** and let it pass on a pull request.
4. **Make it required.** Add the job's check name (`beautifulrepo` in the
   example) to the default branch's ruleset or branch protection, so a broken
   link cannot be merged. **For a private repository on Free, omit this
   enforcement step:** the checks can run, but that plan does not provide
   protected branches or rulesets for private repositories.

A trial on seven unpublished local repositories (2026-10-22) shaped the defaults.
In two of them almost every link finding came from installed `node_modules`
packages, which is why those directories are now always skipped. Two other
findings were real: a missing screenshot, and a link written as
`github.com/...` without `https://`. Without a scheme, Markdown treats such a
link as a relative path, so the checker reports it as missing.

## Keep the pin current

Update the SHA deliberately, and read the release notes and the
[changelog](../CHANGELOG.md) when you do. Dependabot's `github-actions` version updates can propose new commits for
SHA-pinned actions. It does **not** raise vulnerability alerts for SHA-pinned
actions.

## Sources

Reviewed **2026-10-23**:

- [GitHub Docs — Metadata syntax for GitHub Actions](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax):
  composite actions, `$GITHUB_ACTION_PATH`, and step `shell`/`if`/`env`/`continue-on-error`.
- [GitHub Docs — Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use):
  pinning actions to a full-length commit SHA, mutable tags, and Dependabot
  behavior for SHA-pinned actions.

- [GitHub Docs — Disabling or limiting actions for your organization](https://docs.github.com/en/organizations/managing-organization-settings/disabling-or-limiting-github-actions-for-your-organization):
  allow-list entries and full-length SHA requirements.
- [GitHub Docs — GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions):
  included minutes and operating-system cost differences.
- [GitHub Docs — Self-hosted runners](https://docs.github.com/en/actions/reference/runners/self-hosted-runners):
  runner connectivity and security requirements.
- [GitHub Enterprise Server — GitHub Connect](https://docs.github.com/en/enterprise-server@3.20/admin/managing-github-actions-for-your-enterprise/managing-access-to-actions-from-githubcom/enabling-automatic-access-to-githubcom-actions-using-github-connect):
  public action access and outbound connectivity.
- [GitHub Enterprise Server — actions-sync](https://docs.github.com/en/enterprise-server@3.21/admin/managing-github-actions-for-your-enterprise/managing-access-to-actions-from-githubcom/manually-syncing-actions-from-githubcom):
  syncing selected public actions.
- [GitHub Enterprise Cloud with data residency — feature overview](https://docs.github.com/en/enterprise-cloud@latest/admin/data-residency/feature-overview-for-github-enterprise-cloud-with-data-residency):
  Marketplace limits and namespace retirement.
