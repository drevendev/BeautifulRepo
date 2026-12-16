# CODEOWNERS: route reviews without inventing a merge gate

A `CODEOWNERS` file helps contributors discover who can review which files.
It **does not** by itself require approval or prove that a maintainer is
available. For a one-maintainer project with no backup, clear CONTRIBUTING
guidance may be more honest than automated ownership requests.

Start with the [editable example](../templates/CODEOWNERS.template).
It is intentionally stored under `templates/`, **not** as an active
`.github/CODEOWNERS` in BeautifulRepo. Every `@YOUR-*` value is a
placeholder, not a real or verified account.

## 1. Name reviewers who can actually review

Confirm each user or organization team exists, agrees to review that area,
and has **write** access to the repository. An organization team must also be
**visible** and have its *own* write access; individual members' permissions
do not substitute for the team's permission. Do not invent team names,
notification destinations or availability guarantees.

## 2. Use the intended base branch and correct precedence

After adapting the template, propose `.github/CODEOWNERS` in a normal PR.
GitHub searches `.github/`, then the repository root, then `docs/`;
if multiple CODEOWNERS files exist, only the first location is used. Check
for and reconcile older copies before installing a new one. Review routing
uses the **base branch** of a PR, not the proposing feature branch.

Illustrative mapping (the names below are **not** install-ready accounts):

```text
*                   @YOUR-REPO-OWNER
/docs/              @YOUR-DOCS-OWNER
/tools/             @YOUR-TOOLS-OWNER
/.github/CODEOWNERS @YOUR-REPO-OWNER
```

The **last matching pattern** wins. On `docs/setup.md`, `/docs/`
overrides `*`; the owners do not accumulate. To offer more than one eligible
owner for a single pattern, place them on the **same line**. Paths are
case-sensitive. Unlike `.gitignore`, CODEOWNERS does not support `!`
negation or `[abc]` ranges; invalid lines can be ignored. GitHub does
not load a CODEOWNERS file over 3 MB. Make sure the CODEOWNERS file itself
has a verified owner as well.

### Review coverage, not just syntax

A valid file can still leave an important path without the intended owner.
For example, `docs/*` covers direct children but not files in nested
directories. Use `/docs/` if the intended scope is the whole root-level
documentation tree. A later matching pattern with no owners deliberately
removes ownership for that scope; it is not the same as an invalid
negation pattern.

Consider this fictional policy for a project that wants specialist review
for documentation, except generated reference pages:

```text
*                      @YOUR-REPO-OWNER
/docs/                 @YOUR-DOCS-OWNER
/docs/generated/
/docs/generated/README.md @YOUR-DOCS-OWNER
/.github/              @YOUR-REPO-OWNER
```

Before proposing it, make the expected routing explicit. The following
matrix describes the intended last-match results, not observed GitHub
requests. Replace placeholder accounts with verified reviewers.

| Sample changed path | Expected owner | Why |
| --- | --- | --- |
| `README.md` | Repository owner | Default |
| `docs/setup.md` | Documentation owner | Documentation subtree |
| `docs/advanced/setup.md` | Documentation owner | Nested documentation |
| `docs/generated/api/index.md` | None | Intentional ownerless exception |
| `docs/generated/README.md` | Documentation owner | Narrower later override |
| `.github/CODEOWNERS` | Repository owner | Ownership configuration |
| `.github/workflows/quality.yml` | Repository owner | Workflow configuration |

Keep exceptions narrow and documented. An ownerless path does not waive
other required approvals or checks. In particular, do not treat a
syntax-clean response as evidence that all intended paths have owners.

For an actual adoption, compare sample paths against the effective
CODEOWNERS on the intended base revision, including nested files and
exceptions. After integration, use the GitHub file-view ownership
indicator and a subsequent non-draft PR to check the predicted routing.
Record the revision, path, expected owner and observed owner/request
separately. If a sample disagrees, inspect the last matching line and
the account's eligibility before proposing a correction. Do not change
branch protection to make the sample pass.

### Compare the PR base and proposed tree before diagnosing routing

A new `.github/CODEOWNERS` in a feature branch can shadow an older root
`CODEOWNERS` in that branch without changing review routing for the PR that
introduces it. Inspect the committed trees, not just the working directory.
From a clone containing both commits, replace `BASE_SHA` and `HEAD_SHA` with
the exact base and head commit IDs from the PR's current metadata:

```sh
git ls-tree --name-only BASE_SHA -- .github/CODEOWNERS CODEOWNERS docs/CODEOWNERS
git ls-tree --name-only HEAD_SHA -- .github/CODEOWNERS CODEOWNERS docs/CODEOWNERS
```

In a synthetic example, the first command returns `CODEOWNERS` only; the
second returns both `.github/CODEOWNERS` and `CODEOWNERS`. Apply GitHub's
location precedence to each inventory separately: the root file governs
the introducing PR, while the new `.github/` file is the intended candidate
for subsequent PRs once integrated into their base branch. Listing order is
not a precedence rule. Inspect the chosen file's content and mode on the
same revision before assessing its rules.

These commands list committed paths, including any non-regular entries;
they do not validate file type, syntax, size, reviewer access, effective
review requests or branch protection. A failed command or missing revision
means the comparison is incomplete, not that ownership is absent. A fresh
base or head revision requires a fresh comparison. The synthetic inventory
is tested locally in the repository test suite; it is not a GitHub-hosted
review-routing trial.

## 3. Validate through GitHub before trusting it

On the branch containing your adapted file, use the provider's native
syntax-error endpoint (replace the three placeholders):

```sh
gh api --method GET \
  'repos/OWNER/REPO/codeowners/errors?ref=YOUR-BRANCH'
```

A successful response with `"errors": []` means GitHub found no
**reported syntax errors** for that ref, not that your mapping is complete
or reviewers will respond. A 404, permission failure or unavailable API
is **unknown**, not proof of a valid/invalid configuration. Also inspect
the CODEOWNERS file in GitHub for highlighted errors and the file-view
owner badge for sample paths.

After the file is on the PR's **base branch**, open a subsequent
**non-draft** PR touching a matched path and observe the requested reviewer.
Draft PRs do not automatically request code-owner reviews until marked ready.
Record the actual observed request and whether the intended user/team has
permission; do not claim a host test from source inspection alone.

## 4. Keep enforcement separate

CODEOWNERS routes requests; required code-owner approval is configured
**separately** through protected branches or rulesets by authorized admins.
Do not change those settings to make this example pass and do not add
unverified review gates. Where a required code-owner gate exists, approval
from **one** eligible owner on a matching rule normally suffices; listing
two does not require both. Check the actual provider rules before merge.

Recheck owner access, team visibility, pattern precedence and reviewers
when maintainers or repository structure change. If no real reviewer exists,
remove the dead rule rather than leaving a misleading badge.

## Sources and limits

Official material reviewed **2026-12-16**:

- [GitHub: About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)
- [GitHub: List CODEOWNERS errors API](https://docs.github.com/en/rest/repos/repos#list-codeowners-errors)
- [GitHub: Protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)

This guide is a **recipe**, not a tested installation, active ownership
configuration, required review policy or security audit. It changes no
repository settings, credentials or other repositories. For actual merge
judgement, see [evidence-led PR review](pull-request-review.md) and
[maintainer capacity](maintainer-capacity.md).
