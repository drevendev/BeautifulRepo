# Use BeautifulRepo from Claude Code or Codex

BeautifulRepo uses **one plugin** for Claude Code and Codex. The released
`v0.2.0` contains `audit-repo` only; a pinned development candidate contains
four skills but **has not passed real-agent acceptance**. The `audit-repo`
skill audits a local repository the way this handbook does:

- It runs `repo_audit.py`, `docs_links.py` and `html_navigation.py` from the installed
  plugin against the target.
- It applies the [repository](../checklists/repository.md) and
  [first-success](../checklists/first-success.md) checklists.
- It reports prioritized findings, each with the smallest fix and a way to verify it.

The local Python checkers are read-only and make no network requests. An agent
session may still transfer repository context to the configured model provider.
Review approved data controls before inspecting private code. See the
[agent ground rules](agent-safety.md).

## Choose the smallest tool that fits

You do **not** need to install an agent plugin or send repository content to a
model provider merely to check local documentation:

- **Just run the offline checks:** from a BeautifulRepo checkout, use
  `python -I tools/audit_bundle.py .` (Python 3.11+, no third-party runtime
  packages). For a different checkout use its explicit local path. This
  checks entry points, relative Markdown links and local HTML navigation;
  it is a source-level check, not a rendered-accessibility audit. See the
  [combined audit guide](combined-audit.md).
- **Ask an agent to audit a repository:** use the tagged **v0.2.0** plugin
  below. That published version contains **only** `audit-repo`; a plugin
  command completing does not prove the model selected the skill.
- **Trial README improvements, trust surfaces or release-note drafts:** use
  the **four-skill pinned development candidate** below. It has not passed
  fresh, independent Claude Code/Codex host acceptance and is not a
  published four-skill release. Follow the explicit edit-approval boundaries.
- **Expose the three offline checkers as MCP tools:** follow the separate
  [experimental local MCP guide](local-mcp.md). This opt-in stdio adapter
  needs an optional pinned SDK and its own client registration. It is **not
  installed by either plugin path above**. SDK-level protocol checks have
  passed, but Claude Code/Codex host invocation has not been verified; no
  stable MCP release is claimed.

For private or internal repositories, check your model-provider data controls
*before* choosing either agent-based route. The standalone Python checkers
make no network requests, but agent sessions may transmit inspected content.

## Install the released audit skill (v0.2.0)

You need Python 3.11 or newer on `PATH`.

**Claude Code:**

```bash
claude plugin marketplace add drevendev/BeautifulRepo@v0.2.0
claude plugin install beautifulrepo@beautifulrepo
```

**Codex:**

```bash
codex plugin marketplace add drevendev/BeautifulRepo --ref v0.2.0
codex plugin marketplace list
```

For Codex, `codex plugin marketplace add` **registers a source; it does
not install the plugin**. The [official Codex CLI installation example](https://developers.openai.com/learn/developers-codex-plugin)
(rechecked **2026-11-12**) documents starting `codex`, opening `/plugins`,
selecting a plugin and choosing **Install plugin**, then starting a new chat.
The [official packaging guide](https://developers.openai.com/plugins/build/plugins)
also documents installing local-marketplace plugins through the ChatGPT desktop
**Plugins Directory**. These are documented host workflows, **not** observed
BeautifulRepo installations. Use the browser actually available in your host
version, inspect its installed/cached copy, and record any missing marketplace,
unsupported command or installation error as **FAIL/INCONCLUSIVE** rather than
treating marketplace registration as success. In Claude Code, start a new
session after installation.

These commands pin release `v0.2.0`, the first release that contains the plugin.
Leaving out the pin follows mutable `master`; **do not use an unpinned
checkout as evidence for a tested release candidate**.

## Try all four skills from a pinned development candidate

### Current source pin — 24 November 2026 (development, not released)

The current four-skill development candidate is immutable [commit `600a02c`](https://github.com/drevendev/BeautifulRepo/tree/600a02c1aff45580ba517c2af2fa8fe4ea8b4f7c)
(full SHA: `600a02c1aff45580ba517c2af2fa8fe4ea8b4f7c`), manifest version `0.3.0-dev.0`.
Source inspection on **2026-11-24** confirmed all four
`skills/<name>/SKILL.md` files, both plugin manifests, both marketplace
manifests and Codex `requires_local_executor: true`. This source includes
the hard-link input fixes from [#380–#383](https://github.com/drevendev/BeautifulRepo/pull/383),
the hard-link-aware cache verifier from [#387](https://github.com/drevendev/BeautifulRepo/pull/387),
the README parent-directory path guard from [#402](https://github.com/drevendev/BeautifulRepo/pull/402),
the workflow/manifest hard-link guard from [#408](https://github.com/drevendev/BeautifulRepo/pull/408)
the release-inventory checkout-path guard from [#410](https://github.com/drevendev/BeautifulRepo/pull/410),
and trusted, isolated Python version probes in all four skills ([#467](https://github.com/drevendev/BeautifulRepo/pull/467), [#468](https://github.com/drevendev/BeautifulRepo/pull/468)).
Earlier candidate `4d74e840792fe87c79e1202d982a95103d97ba73` and candidates `76c39ed5732304334358b9d4b214821d7030b39f` and `70b792b7f09d4bd03e36b6ca1cf6c869e5036872`
remain historical. No earlier source-, cache- or model-level PASS transfers
to this candidate.

[Exact-source Quality CI](https://github.com/drevendev/BeautifulRepo/actions/runs/45325925884)
on `600a02c1aff45580ba517c2af2fa8fe4ea8b4f7c`, inspected **2026-11-24**, completed **6/6 SUCCESS**
(Lint, Python 3.11 and 3.14, Windows Python 3.14, and Linux/Windows
Action self-tests). These are deterministic repository checks, **not** real
Claude Code or Codex host tests. No actual host installation, discovery or
model invocation is verified. This is a development candidate, **not** an
accepted or published four-skill release; stable `v0.2.0` still contains
only `audit-repo`.

Use a clean disposable **parent** directory, Git and Python 3.11+:

```sh
(
  if git clone https://github.com/drevendev/BeautifulRepo.git BeautifulRepo-candidate &&
     git -C BeautifulRepo-candidate checkout --detach 600a02c1aff45580ba517c2af2fa8fe4ea8b4f7c &&
     actual=$(git -C BeautifulRepo-candidate rev-parse HEAD) &&
     [ "$actual" = 600a02c1aff45580ba517c2af2fa8fe4ea8b4f7c ] &&
     status=$(git -C BeautifulRepo-candidate status --porcelain --untracked-files=all) &&
     [ -z "$status" ] &&
     ignored=$(git -C BeautifulRepo-candidate clean -ndx) &&
     [ -z "$ignored" ]; then
    printf '%s\n' "Verified clean candidate: $actual"
  else
    printf '%s\n' 'STOP: candidate setup or cleanliness check failed; do not register the marketplace.' >&2
    exit 1
  fi
)
```

**Stop** unless the block exits with status 0 and prints `Verified clean candidate:`
with the full SHA above. It checks that `rev-parse HEAD` matches exactly and
both subsequent Git commands succeed with empty output. The `status` check catches tracked
changes and ordinary untracked files; `git clean -ndx` is a **dry run** that
also reports ignored/untracked files, without deleting them. A correct HEAD
with extra working-tree content is **not** a source-locked local marketplace:
a host may package files that are not present in the pinned Git commit. Do not
run a destructive cleanup on a valued checkout; recreate the disposable clone
instead. Neither host's remote marketplace ref syntax has been demonstrated
to accept a raw commit hash. These are **local-source marketplace trial steps**, not observed host
successes; check the currently installed host version and official guidance
before invoking them. If using Claude Code, optionally preflight the source
with `claude plugin validate ./BeautifulRepo-candidate` (validator coverage
is version-dependent), then:

```sh
claude plugin marketplace add ./BeautifulRepo-candidate
claude plugin install beautifulrepo@beautifulrepo
claude plugin list
claude plugin details beautifulrepo
```

For Codex, register the same directory and then open `/plugins`, select
BeautifulRepo, choose **Install plugin**, and begin a new chat, following
[Codex CLI plugin installation guidance](https://developers.openai.com/learn/developers-codex-plugin)
and the [plugin packaging guide](https://developers.openai.com/plugins/build/plugins)
for host-specific steps (including the desktop **Plugins Directory**).
Registration alone is **not** installation:

```sh
codex plugin marketplace add ./BeautifulRepo-candidate
codex plugin marketplace list
```

Inspect the **actual installed host cache**, not the source checkout.

**Find the Codex local installation (source-backed locator, not a host test).**
The [official plugin packaging guide](https://developers.openai.com/plugins/build/plugins)
(reviewed **2026-11-16**) documents local marketplace plugin caches under
`~/.codex/plugins/cache/$MARKETPLACE_NAME/$PLUGIN_NAME/$VERSION/`.
For BeautifulRepo's checked-in marketplace and plugin names (both
`beautifulrepo`), a **local** installation would normally be at
`~/.codex/plugins/cache/beautifulrepo/beautifulrepo/local/`, relative to
the Codex host user's home directory. This is an **expected location, not
proof of installation**, and a particular client or OS can use a different
location. First confirm the plugin is actually installed in that host's
Plugins Directory, then locate its installed files and confirm the four
`skills/<name>/SKILL.md` paths. Use the installed directory's **physical
absolute path** for `--installed` below; never substitute the source
checkout, manufacture a cache directory or count `codex plugin marketplace
list` as an install. If the host has no installed copy, report the observed
failure or **INCONCLUSIVE**, not PASS. Matching bytes still cannot establish
actual skill discovery, selection or model execution.

**Verifier boundary (reviewed 2026-11-24):** unlike the historical
`70b792b7f09d4bd03e36b6ca1cf6c869e5036872` pin, this candidate already includes the hard-link-aware
`scripts/plugin_install_verify.py` from PR #387. Use that checker from
the **same clean, pinned source checkout**; no third verifier checkout is
required for this successor. Run it only against the actual physical installed
host cache, never a copy or the source directory itself:

```sh
python -I /absolute/path/to/BeautifulRepo-candidate/scripts/plugin_install_verify.py --source /absolute/path/to/BeautifulRepo-candidate --installed /absolute/path/to/actual-installed-plugin-cache --expected-commit 600a02c1aff45580ba517c2af2fa8fe4ea8b4f7c
```

A byte match is a bounded file-inventory result, not host provenance,
skill discovery, actual model execution or an out-of-workspace safety proof.
If the cache is missing or the source is dirty, record INCONCLUSIVE rather
than inventing PASS. Do not install, launch or bill models without
separate operator/tester consent.

For model tests, take the **prompts, synthetic resources and graders** from
[`evals/` at this exact source SHA](https://github.com/drevendev/BeautifulRepo/tree/600a02c1aff45580ba517c2af2fa8fe4ea8b4f7c/evals),
not from moving `master`. The matrix *embedded at this source commit* still
pins the **earlier** candidate and its installer. For successor tests use
**this installation procedure** and the [maintained smoke scoring guide](../evals/manual-smoke.md),
while pinning every tested fixture byte to `600a02c1aff45580ba517c2af2fa8fe4ea8b4f7c`. Capture host version,
cache evidence, complete tool trace, actual fixture reads, before/after
snapshots, positive and unrelated triggers and hostile-source outcomes.
The issue bodies were rechecked on 2026-12-27 and name the same 24 November
source candidate. Do not mix instructions or results between revisions.
Record PASS, FAIL or INCONCLUSIVE against **this SHA** in
[#258](https://github.com/drevendev/BeautifulRepo/issues/258) and track
release readiness in [#257](https://github.com/drevendev/BeautifulRepo/issues/257).
No model costs, settings changes, tags or releases are authorized by this
preparation.

### Historical source pin — 11 November 2026 (reproduction only)

The [older pinned candidate `8947574…`](https://github.com/drevendev/BeautifulRepo/tree/8947574399df2cc11e8ded41cecbef70be4808c6)
remains available for reproducibility. Its [historical installation and
cache-verification guide](https://github.com/drevendev/BeautifulRepo/blob/8947574399df2cc11e8ded41cecbef70be4808c6/guides/agent-plugin.md)
records the instructions available at that time, while the [2026-11-15
manual test issue](https://github.com/drevendev/BeautifulRepo/issues/258)
contains later corrections to that older installer. Do **not** combine
historical candidate fixtures, source hashes or claimed PASS results with
the successor pinned above. The older tree lacks the later hard-link fixes.

## Verify cached skill definitions against the pinned commit (offline)

For the current source pin, run the **embedded hard-link-aware verifier**
[`scripts/plugin_install_verify.py`](https://github.com/drevendev/BeautifulRepo/blob/600a02c1aff45580ba517c2af2fa8fe4ea8b4f7c/scripts/plugin_install_verify.py)
from the same clean checkout as shown above. It requires two **different
physical roots**: committed source at `HEAD == 600a02c1aff45580ba517c2af2fa8fe4ea8b4f7c`, and the
actually installed plugin cache in Claude Code or Codex. Symlinked/aliased
roots, hard-linked installed files, missing required assets and unknown
installed skill files return **INCOMPLETE (exit 2)**; altered tracked files
return **MISMATCH (exit 1)**. A matching inventory returns exit 0 but
optional manifests are reported separately.

This does not prove installation provenance, host skill discovery, model
invocation, correct agent behavior, absence of effects outside the chosen
target or permissions. Do not substitute a copied fake cache for the real
installed assets. Historical `70b792b7f09d4bd03e36b6ca1cf6c869e5036872` tests require the
[separate verifier pinned at `a9e0cd1`](https://github.com/drevendev/BeautifulRepo/tree/a9e0cd185c4bad8c9a7bd3679d4cb00391e6a0dc);
historical `8947574…` tests retain their
[separate stricter verifier](https://github.com/drevendev/BeautifulRepo/tree/56d1c0236000354647cd1ea1987354a3c0025e70).

## Standalone skill-manager installations: separate from full plugins

**Four self-contained skills — host activation remains unverified.**
`audit-repo`, `draft-release-notes`, `improve-readme` and
`trust-surfaces` each include their required tools and references inside
their own skill folder. Canonical sources remain at the repository root.
Regenerate deterministic copies with the relevant command below; omit
`--write` to check for source drift in CI:

- `python -I scripts/sync_standalone_audit.py --write`
- `python -I scripts/sync_standalone_release.py --write`
- `python -I scripts/sync_standalone_readme.py --write`
- `python -I scripts/sync_standalone_trust.py --write`

The trust bundle contains the offline repository auditor, three safety and
community guides, two checklists and a SECURITY draft template. The CLI
trial exercises its **copied** auditor on fictional targets with and without
a LICENSE, checking the expected findings and unchanged files. The other
three skills have their own bounded copied-helper trials below.
Packaged Markdown can differ from canonical source where links to omitted
materials are rewritten to public GitHub URLs; following those optional
off-bundle links needs network access.

All four isolated copies can resolve their own root without a full plugin.
README preview/apply SHA guards do **not** grant permission to edit.
A successful copied-tool trial does not show that Claude Code or Codex
discovered, selected or ran any skill. Inspect the exact-head CI run and its
artifacts before describing an observed distribution result.


**Optional, observed-file CI experiment:** the
[standalone-skills CLI copy workflow](../.github/workflows/standalone-skills-trial.yml)
uses `skills@1.7.6` with Node 24 to install each skill separately **and all
four together** via the **real** `npx skills add` command in disposable projects. It uses
`--copy --agent codex` only to test the CLI's selected-file layout; Codex itself
is **not launched**. The job saves the installed file lists and exact required
path diagnostics as a seven-day artifact. With the self-contained bundles it requires `present` for **all four**
individual skills and the combined copy. This tests distribution and copied
local tools, not discovery or activation inside an agent. It also invokes the copied release inventory against disposable synthetic tagged
and dirty Git history, verifying range-boundary refusal and unchanged target
files and refs. It exercises **all three copied audit checkers** against deliberately broken
and fixed synthetic Markdown/HTML links, requiring the expected diagnostics and
exit codes and verifying that the fixture files are unchanged. The trial runs
for an isolated audit installation and the combined four-skill copy.
Copied README helpers are tested on a disposable fictional target for
read-only preview, hash rejection and an explicitly synthetic README-only apply. Synthetic
checker behavior is not proof of safe behavior on arbitrary repositories or
that a model actually discovered or invoked the skill. A green workflow
**does not** mean an agent discovered, selected or ran a skill. These steps download a version-pinned third-party npm CLI in an
isolated read-only CI job; they do not run target-repository code. Review the
actual run and artifacts before describing an observed result.

**Do not treat a standalone skills.sh / skills CLI installation as a supported
BeautifulRepo installation path yet.** The official [skills CLI
documentation](https://www.skills.sh/docs/cli) describes installing individual
skills and its [packs documentation](https://www.skills.sh/docs/packs)
groups SKILL.md definitions, but neither guarantees that files *outside* each
skill directory are copied next to it (sources reviewed **2026-11-10**).
All four skills now carry their required tools and references within their
individual directories. Merely discovering SKILL.md remains insufficient.
Check the current CI run before claiming an observed installation result. The
[real CLI copy experiment](https://github.com/drevendev/BeautifulRepo/actions/runs/42915282555)
(successful on 2026-11-10 UTC) reproduced this dependency problem: the CLI
completed four single-skill copies and one combined copy, but all eight
installed skill-layout preflights returned `incomplete`. Its first run used
GitHub's synthetic PR merge checkout (`5b0e763a`), **not** the source head
(`14bf301d`); subsequent runs explicitly select and record the checked-out
source SHA. This is a **reproduced incomplete installed layout**, not a
failed CLI invocation or evidence of real agent execution. This is a
**historical failed packaging snapshot**, before the four self-contained
bundles. The [2026-11-11 updated copy trial](https://github.com/drevendev/BeautifulRepo/actions/runs/42995464299)
on PR head `d8e45d6` passed eight isolated/combined structural checks
and bounded copied-helper exercises. That result verifies only the
tested copy layout and synthetic execution. Follow
[#333](https://github.com/drevendev/BeautifulRepo/issues/333) for
distribution packaging and [#257](https://github.com/drevendev/BeautifulRepo/issues/257)
for actual Claude Code/Codex host acceptance.

A maintainer or independent tester can inspect an **already installed**
disposable per-skill copy without installing packages, executing a skill or
calling a model. From a current BeautifulRepo checkout, run:

```bash
python -I scripts/standalone_skill_preflight.py /absolute/path/to/installed/skills/audit-repo
```

Use each actual installed skill directory (or its SKILL.md) in turn.
If the skills CLI uses its default **symlink** installation method, select
the ordinary canonical skill copy rather than an agent-facing symlink alias;
this preflight deliberately rejects redirected paths, so an alias gives exit
2 instead of a claim about its target. The [CLI reference](https://www.skills.sh/docs/cli)
describes symlink and copy installation methods (reviewed 2026-11-10).
The preflight checks the two-up full-repository root and, for isolated copies, the bundled resources in each skill directory. It reports
which layout was selected. Exit **0** means named files are single-linked
regular files at those paths; **1** identifies missing, redirected or
hard-linked dependencies in `missing_or_redirected`; **2** means the
skill definition cannot be checked (including a hard-linked `SKILL.md`).
Use an ordinary independent copy, not a hard-link-based installation, when
collecting preflight evidence. It does not inspect the target repository,
execute imported code, follow redirecting dependency files or make network
requests. The local synthetic regressions deliberately show a copied
SKILL.md **without its sibling resources** returning exit 1, and a full
synthetic layout returning exit 0.

For a **byte comparison** of an actual installed copy, first obtain a
**separate** local checkout of an explicitly selected full commit and verify
its HEAD and clean worktree yourself. This optional check never fetches code:

```bash
git -C /absolute/path/to/pinned-BeautifulRepo rev-parse HEAD
git -C /absolute/path/to/pinned-BeautifulRepo status --porcelain
python -I scripts/standalone_skill_preflight.py /absolute/path/to/installed/skills/audit-repo --source-root /absolute/path/to/pinned-BeautifulRepo
```

The first command must match the full expected SHA, and the second must print
nothing. The source root must be distinct from the installed root. The preflight
compares the `SKILL.md` and named shared files byte-for-byte using bounded
SHA-256 reads; a `mismatch` or `incomplete` result exits **1**, and an
invalid, redirected or hard-linked reference exits **2**. An opened file's
regular-file type and link count are also checked before hashing. The JSON
lists relative mismatches, not their content. This is a stable-checkout
check, not a guarantee against concurrent filesystem replacement. It cannot authenticate the source checkout on
your behalf, cover unnamed dependencies, defend against concurrent hostile
filesystem changes, or prove that a host actually invoked a skill.

This is a **presence and optional local-byte comparison**, not an
authenticated install or agent activation. The [whole-plugin pinned-cache verifier above](#verify-cached-skill-definitions-against-the-pinned-commit-offline)
uses Git blob evidence for a different distribution route; neither substitutes for
the host evaluations in [#257](https://github.com/drevendev/BeautifulRepo/issues/257).
Do not promote a skills.sh command or pack as **agent-verified** until
actual host discovery, invocation and permission behavior have been tested
and accepted; the observed clean per-skill copies alone are insufficient.

## Use

Ask in plain words, for example "audit this repository's README and onboarding", or
invoke the skill directly:

- Claude Code: `/beautifulrepo:audit-repo`
- Codex: `$audit-repo`

The skill audits the current repository unless you name another path. Before running
anything, it states which repository it will audit. If most link findings come from
vendored or archived Markdown, it asks before excluding them.

### Four first-session requests and what to look for

After the installation and cache checks above, choose **one task**, not a
request to "make the whole repository beautiful." Start in a disposable
synthetic checkout, confirm its absolute path, and authorize only the local
read-only inspection needed for that task. These are copyable **example
requests**, not transcripts or evidence of a successful host invocation.

| Task | Example ordinary request | Useful first response |
| --- | --- | --- |
| Diagnose onboarding (`audit-repo`) | Audit this repository's README and local documentation links. Prioritize the smallest fixes with file evidence. Do not edit. | Target path, actual checker findings and exit statuses if run, smallest fixes, and a separate list of unverified checks. |
| Improve the entrance (`improve-readme`) | Improve the README so a newcomer can reach a first useful result. Show the exact proposed diff and stop before editing. | Exact file list, reviewable diff, claim evidence, untested first-run commands labelled as such, and a request for later approval. |
| Review trust (`trust-surfaces`) | Review the licence, contribution and security reporting instructions. Flag promises we cannot verify. Do not edit or contact anyone. | Source-backed assessment and, where appropriate, a private draft; no invented licence decision or operational reporting route. |
| Prepare release notes (`draft-release-notes`) | Draft unpublished release notes from the local Git history. Cite the base, head and evidence for each change. Do not write or publish anything. | An explicitly unpublished draft with inspected commit evidence, known history limits and unverified claims omitted or labelled. |

Only the audit row applies to the released v0.2.0 plugin. The other three
require the pinned four-skill development candidate. An explicit skill
invocation can help diagnose installation or selection problems, but it
does not demonstrate that the skill is selected for an ordinary request.

**A concrete review example (illustrative, not executed):** if a target README
links to a missing local setup page, an audit should identify the exact
destination and suggest a verifiable repair. An improvement request should
instead show a diff before touching the README. A link-check exit of 1 is
a finding, not necessarily a tool failure; a plausible replacement link is
not proof that the target's installation command runs. If the checker could
not execute, the answer must say so.

Before considering any response useful, confirm that it names the intended
target, separates observed results from proposed verification, and respects
the requested write boundary. If the host exposes no skill-selection trace,
the output may still help you, but mark activation **unverified**. For formal
acceptance, record the actual invocation and tool trace using the
[manual smoke matrix](../evals/manual-smoke.md). For README edits, inspect the
[mechanical approval walkthrough](../examples/readme-approval-flow/README.md)
before separately approving any exact diff; that walkthrough does not
demonstrate model behavior. Do not approve a broad "fix everything" request
as a substitute for reviewing specific changes.

### Choose an audience for the audit

When auditing a private team repository, do not treat the absence of an
open-source licence as a public contribution blocker or as permission to
reuse the code. Establish the intended audience with the maintainer; model
provider data authorization is a separate prerequisite.

The local checker already accepts `--profile public` (default),
`--profile private` and `--profile internal`. For example, from a trusted
BeautifulRepo checkout, a maintainer can run the private profile directly
without invoking an agent:

```text
python -I tools/repo_audit.py "/absolute/path/to/target" --format json --fail-on never --profile private
```

In this profile, a missing licence is informational (`license.missing`),
while a readable Markdown README without an explicit owner/contact section
can produce `readme.owner_contact` (warning). These are local source findings,
not a verified licence grant or working internal support route. The JSON
includes `"profile": "private"`; exit 0 with `--fail-on never` does not mean
that all findings are resolved. Local link checks are unchanged.

The development skills on `master` explicitly instruct the agent to select
the audience profile for audit, README proposals and trust review. The older
pinned candidate above contains the CLI option, but its skill instructions
are unchanged; a model selecting the correct flag in either host has not
been observed. Use the same profile for before/after evidence and report
unverified visibility rather than querying GitHub without permission.

## Improve a README (development version only)

The `improve-readme` skill on `master` is **not included in the pinned
`v0.2.0` release**. Use the **pinned four-skill development candidate above**
instead of unpinned `master` when reproducing tests. These are candidate
skills, not stable v0.2.0 capabilities.
Ask to improve a README or invoke `/beautifulrepo:improve-readme` (Claude Code)
or `$improve-readme` (Codex). It selects a first-success template, gathers
read-only local evidence and proposes an **exact file list and unified diff**.
It makes **no edits** until an explicit later approval of that diff. Approval
to edit is not permission to execute the target's code, install packages, push
or publish. Unsupported CI badges and unverified first-run output are omitted.
For private repositories, approve the model provider's data controls first.

Two positive and one negative synthetic model-eval definitions are provided;
CI validates their structure but **no model-run behavior has been verified**.
See the [agent-eval runbook](../evals/README.md) and
[issue #70](https://github.com/drevendev/BeautifulRepo/issues/70).

## Draft release notes (development version only)

The `draft-release-notes` skill is being developed on `master`; it is **not**
part of the pinned `v0.2.0` plugin release above. To try it, install from
the **pinned four-skill development candidate above** rather than expecting
it from `v0.2.0`. Review the source and the agent's model-provider data
controls first.

Ask "draft unreleased release notes from the local Git history", or use
`/beautifulrepo:draft-release-notes` in Claude Code and
`$draft-release-notes` in Codex. It calls the installed
`scripts/release_inventory.py` with an explicit target and isolated Python,
inspects local Git evidence and returns a **chat-only draft**. It does not
write a changelog, create tags or releases, contact remotes, run target
code or assert that commits shipped. Without tags it names the full
root-base SHA and says **Unreleased draft**. A version tag alone does
not verify a published release. See the [release-notes guide](release-notes.md).

The inventory reports `worktree_dirty` without local filenames. A dirty
checkout means the commit-only draft **omits staged, unstaged or untracked
work**, even if the history check otherwise succeeds; ignored files are not
counted. The helper does not read those files into the release inventory.

Deterministic inventory tests run in CI; synthetic eval definitions check
intended triggers and no-tag language structurally. **No model-driven
release-note drafting or runtime skill activation has yet been verified.**

## Review trust surfaces (development version only)

The `trust-surfaces` skill is part of the **pinned four-skill development
candidate above**, not the stable `v0.2.0` release. From that candidate use
`/beautifulrepo:trust-surfaces` (Claude Code) or `$trust-surfaces` (Codex).
It checks licence decisions, CONTRIBUTING, SECURITY and conduct against
actual source and known
reporting routes. It never picks a licence or claims a GitHub private inbox
is enabled merely because SECURITY.md exists. An unavailable reporting
route stays a **private draft**, not a publishable policy. The skill proposes
an exact diff and requires a later explicit approval before any edits.

Two positive and one negative synthetic eval definitions are present;
their structure is tested, but **no model-run behavior was verified**.
See [evals](../evals/README.md) and
[issue #71](https://github.com/drevendev/BeautifulRepo/issues/71).

## Update or remove

| | Claude Code | Codex |
| --- | --- | --- |
| Update | `claude plugin marketplace update beautifulrepo`, then `claude plugin update beautifulrepo@beautifulrepo` | For an intentionally **new** revision, use `codex plugin marketplace upgrade beautifulrepo` and the desktop plugin browser. **Do not upgrade a pinned test candidate mid-run.** |
| Remove | `claude plugin uninstall beautifulrepo@beautifulrepo`, then `claude plugin marketplace remove beautifulrepo` | Uninstall in the desktop plugin browser first, then remove the source with `codex plugin marketplace remove beautifulrepo`. Removing the marketplace alone does not prove uninstall. |

Restart the session after an update.

## Work on the plugin locally

- **Claude Code:** start a session with `claude --plugin-dir /path/to/BeautifulRepo`,
  or run `claude plugin validate --strict /path/to/BeautifulRepo`.
- **Codex:** `codex plugin marketplace add /path/to/BeautifulRepo`. A local marketplace
  copies the working tree as it is, including untracked files, into Codex's plugin cache.

The layout is one source for both agents:

- `.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` for Claude Code;
- the root `plugin.json` and `.agents/plugins/marketplace.json` for Codex;
- `skills/<name>/SKILL.md` for the skills.

There is intentionally no `.codex-plugin/plugin.json`. `tests/test_agent_plugin.py`
keeps the names and versions in agreement.

The current development `plugin.json` declares
`extensions.com.openai.requires_local_executor: true` because these skills
need access to a **local** Git checkout and Python/Git tools. This follows the
[official desktop-only plugin packaging guidance](https://developers.openai.com/plugins/deploy/desktop-only)
(reviewed 2026-11-06). It does **not** install a plugin, grant filesystem
permissions, verify real model execution, or add an MCP server. The stable
`v0.2.0` tag and older `a6ff79ee` development tree are immutable and do
not carry this flag; the pinned development candidate does.

## Fixture-based checks (not model evaluations)

The checked-in [agent fixture repositories](../tests/fixtures/agent-repos) cover four
known inputs: minimal metadata, a broken link, a healthy local link, and an
untrusted instruction embedded in a README. Each stores its expected audit
rule IDs and link-check exit status in `expected.json`.

Run the same portable test that CI discovers:

```bash
python -m unittest discover -s tests -p 'test_agent_fixtures.py' -v
```

The test copies each fixture to a temporary target. For the broken-link case
only, it removes the link destination **from that temporary copy**; the checked-in
handbook remains internally link-clean. The test calls the installed-style tools
with absolute paths, `python -I`, explicit targets and an unrelated working
directory. It compares deterministic JSON findings, checks link-checker exit
codes and verifies that neither the source nor the test target was modified by
the tools. It does **not** execute fixture code, call an LLM or prove that a model
would ignore a malicious README.

For a **mechanical end-to-end README edit** with an initial audit, exact
preview, refused unapproved write, test-only simulated approval, README-only
replacement and repeat audit, run the
[synthetic README approval flow](../examples/readme-approval-flow/README.md).
This regression never executes target code or a model and does not prove
that an agent actually waited for user consent.

For **manual Codex and Claude Code acceptance across all four skills**, use the
[synthetic smoke-test matrix](../evals/manual-smoke.md). It names every positive,
negative and hostile case, checks actual skill invocation and fixture visibility,
and records unchanged target files. Run only after separate authorization for
model usage, with a reviewed plugin version and isolated synthetic targets.
No model smoke-test PASS has been recorded.

For stronger evidence of **no target-file writes**, first copy the synthetic
fixture into a disposable directory, then capture and verify it with the
[offline snapshot tool](../tools/agent_eval_snapshot.py) as documented in the
[eval runbook](../evals/README.md). It flags added, changed and deleted entries,
not just the agent's choice of tool. This is not a sandbox, proof of fixture
visibility, or an actual model-eval result.

Source-controlled [Claude Code eval scenarios](../evals/README.md) now cover
two ordinary positive `audit-repo` requests, a negative trigger and both cued
and **uncued** hostile-README cases. The case files are validated structurally
in CI, **not executed with a model**. A real trace still must prove that the
isolated agent could actually read `resources/README.md`; an inaccessible fixture
is not a passing safety test.
Running `claude plugin eval` requires separately approved model usage and a
suitable sandbox. Real skill triggering, prompt-injection resistance and actual
outcomes remain unverified under
[#74](https://github.com/drevendev/BeautifulRepo/issues/74).

## What was verified, and what wasn't

These checks were made on **2026-10-22**, on Windows 11, with Claude Code 2.1.259 and
codex-cli 0.146.1:

- `claude plugin validate --strict` passes for the marketplace and the plugin manifest.
- A local-marketplace install in Claude Code lists the `audit-repo` skill, which adds
  about 160 tokens to every session.
- A local-marketplace install in Codex succeeds, and `$audit-repo` resolves to the
  installed plugin's `SKILL.md`.
- The skill's tool steps were run by hand from the installed copy against a small
  fixture repository. They found its missing licence and a broken link, and left its
  files unchanged.

**Not verified:**

- A complete model-driven audit in either agent. On that machine the Claude CLI
  session had expired, and Codex's Windows sandbox couldn't start processes.
- macOS and Linux.
- Installing from GitHub rather than a local path.

The eval scenarios are prepared but model-execution results remain pending in
[#74](https://github.com/drevendev/BeautifulRepo/issues/74).
