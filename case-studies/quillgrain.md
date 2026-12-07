# Quillgrain: a first-run and reporting-route source baseline

**Status, 2026-11-01:** source-only, **not a completed before/after case**.
The two targets were read at immutable revisions. No target repository was edited,
no commands were executed in a clean checkout, and no accessibility, model or
human editorial-quality result was measured.

This is a practical intake for [the real-case workflow](README.md), not an
endorsement of untested instructions. At that initial intake, the target PR,
after-merge snapshot, actual stdout/stderr, private-reporting verification and
rendered evidence were still missing. BeautifulRepo maintenance does **not**
authorize changing either target.

<a name="evidence-map--updated-2026-12-04"></a>

<a name="evidence-map--updated-2026-12-07"></a>

## Evidence map

**Evidence map updated:** 2026-12-07.

This case now includes historical upstream CI output as well as pinned source
observations. Choose the evidence that matches the claim you want to make:

- [Original source baseline](#target-and-pinned-source) — inspected README,
  package metadata and reporting instructions; no local execution.
- [Engine and agent-skill follow-up](#follow-up-the-first-success-route-changed-source-review-2026-11-16)
  — source observations, not proof of skill discovery or invocation.
- [Pinned two-repository trial](#2026-11-29-a-copyable-pinned-two-repository-trial)
  — a proposed Bash recipe, syntax-checked but not executed end to end.
- [Common pack CI output](#observed-upstream-ci-output--reviewed-2026-11-29)
  — observed upstream validation and public build output using engine rc4.
- [Engine CLI CI output](#observed-engine-ci-output--reviewed-2026-12-02)
  — observed upstream synthetic check stdout using engine rc5 on two Python
  versions; editorial quality remains unmeasured.

- [Failure-path evidence and reader-side probe](#failure-path-evidence-and-a-reader-side-probe--reviewed-2026-12-04)
  — exact merged-revision upstream CI, a bounded in-process regression and a
  proposed missing-context subprocess probe (not executed).

- [Distribution evidence](#distribution-evidence-is-not-an-installed-first-run--reviewed-2026-12-07)
  — observed wheel/sdist build and audit output; no installed-distribution test.

**Still open:** an independent clean-checkout run with observed exit codes,
a missing-context failure transcript, an actual report artifact inspection,
live private-reporting verification, host invocation and rendered
accessibility evidence. The case also lacks an authorized target-side
intervention and paired before/after audits. The upstream receipts below do
not close those gaps. See [case #83](https://github.com/drevendev/BeautifulRepo/issues/83).

## Target and pinned source

- **CLI engine:** [drevendev/Quillgrain](https://github.com/drevendev/Quillgrain),
  commit [`4e1cf298b3c5b0697c7a3912c10a833c67f9af6c`](https://github.com/drevendev/Quillgrain/commit/4e1cf298b3c5b0697c7a3912c10a833c67f9af6c).
  The [README](https://github.com/drevendev/Quillgrain/blob/4e1cf298b3c5b0697c7a3912c10a833c67f9af6c/README.md)
  describes a local, non-generative check; [`pyproject.toml`](https://github.com/drevendev/Quillgrain/blob/4e1cf298b3c5b0697c7a3912c10a833c67f9af6c/pyproject.toml)
  declares Python 3.11+, MIT and version `0.1.0rc4`.
- **Public data pack:** [drevendev/Quillgrain_Voice_Common](https://github.com/drevendev/Quillgrain_Voice_Common),
  commit [`892adbf4ba2cd29bac1c687d1a87bf103056c51b`](https://github.com/drevendev/Quillgrain_Voice_Common/commit/892adbf4ba2cd29bac1c687d1a87bf103056c51b).
  Its [README](https://github.com/drevendev/Quillgrain_Voice_Common/blob/892adbf4ba2cd29bac1c687d1a87bf103056c51b/README.md)
  calls version `0.5.0` a **candidate awaiting human review**, not a validated
  voice. It describes synthetic examples, not measured human authorship.
- **Inspection method:** GitHub source-file reads on 2026-11-01, without a
  fresh clone. The historical [case issue #83](https://github.com/drevendev/BeautifulRepo/issues/83)
  names `Quillgrain_Common` and `0.1.0rc1`; those names/version claims no longer
  describe the inspected default-branch files. No release/tag status was
  independently checked.

## Where a first-time reader gets stuck

1. **The engine's first command path assumes PowerShell.** The engine README
   gives a complete PowerShell sequence including `qg doctor`, pack validation,
   a public synthetic build, `qg check` and tests, but gives POSIX users only
   the executable substitutions. A POSIX newcomer has to translate the entire
   sequence. This is a *documentation-onboarding* finding, not a CLI defect.
2. **The engine does not show an observed result.** The README's synthetic
   `qg check` command writes `out/check.json`, but the landing path does not
   show the command's exit status or a small, redacted example of the resulting
   report. A prospective user cannot tell what a successful diagnostic looks
   like before installing it.
3. **The pack is a separate, versioned product.** The Common README includes
   `qg pack validate` and `qg pack build` examples, but does not give a
   complete pinned-engine install from a clean checkout. Its
   [public workflow](https://github.com/drevendev/Quillgrain_Voice_Common/blob/892adbf4ba2cd29bac1c687d1a87bf103056c51b/.github/workflows/validate.yml)
   does pin Quillgrain at
   [`fd15cc3f13ebfc86d5634e3d03e408886f3334a7`](https://github.com/drevendev/Quillgrain/commit/fd15cc3f13ebfc86d5634e3d03e408886f3334a7),
   installs it, validates the pack and compiles declared modes. The pin is
   deliberately distinct from the inspected engine head; do not silently
   upgrade it. The Common README and workflow **both use `--public`** for
   builds, so the older case issue's flag discrepancy is not reproduced here.
4. **A reporting route cannot be inferred from wording.** The engine's
   [SECURITY.md](https://github.com/drevendev/Quillgrain/blob/4e1cf298b3c5b0697c7a3912c10a833c67f9af6c/SECURITY.md)
   points to GitHub private security reporting *where available*. Issue #83
   recorded it disabled on 2026-10-22, but that is historical; the current API
   setting was **not** verified in this intake. Do not publish a guaranteed
   confidential route before checking that it exists.

## Reproduction plan — not executed

For the **engine**, a target-side documentation improvement could include a
full POSIX path equivalent to the current PowerShell instructions:

```sh
git clone https://github.com/drevendev/Quillgrain.git
cd Quillgrain
git checkout 4e1cf298b3c5b0697c7a3912c10a833c67f9af6c
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/qg doctor
.venv/bin/qg pack validate --pack examples/synthetic/common
.venv/bin/qg pack build --pack examples/synthetic/common --register essay --public --out out/demo
.venv/bin/qg check --draft examples/synthetic/draft.md --context out/demo/context.json --out out/check.json
.venv/bin/python -m json.tool out/check.json
```

**These commands are derived from source, not verified output.** Installation
needs network access and third-party packages. The path above is an
illustrative candidate to test in a throwaway clean clone, not a success
transcript or an endorsed dependency audit. A separate run should repeat the
check with a missing context file and record the actual nonzero exit,
stdout/stderr and whether it changes existing output.

For **Common**, use the workflow's exact engine pin when trying to reproduce
the pack validation, not whichever `master` happens to contain the latest
engine. Observe all four declared registers in both languages and the
`--public` behavior. Do not treat passing format checks as evidence of a
human-approved editorial voice.

## Smallest useful change and acceptance

The target maintainer could add one copyable POSIX command block and a
**real, minimal, non-sensitive `qg check` output excerpt** to the engine
README; Common could add a pinned clean-install route and explain why CI
pins the engine. Before changing SECURITY.md, read the live private-reporting
setting; enabling it is an administrative choice, not part of this case.
Releases, tags and consumer installs are likewise outside this baseline.

A complete before/after case requires an **authorized target PR**, an after
merge SHA, audits with one pinned BeautifulRepo tool revision, a fresh-clone
successful first run and failure path with observed output, target-native CI,
narrow light/dark observations with text alternatives, and explicit
accessibility and human-review limits. None is asserted here.

**Current decision:** preserve this as a traceable baseline for
[case #83](https://github.com/drevendev/BeautifulRepo/issues/83);
do not call the case complete or claim a target change.

## Follow-up: the first-success route changed (source review, 2026-11-16)

This is a **second source snapshot**, not an after-merge test. No target PR,
clean install, model-host invocation or CLI output was observed for this follow-up.
Keep the 2026-11-01 revisions above as the original intake, rather than
silently replacing them with newer source.

- The [engine at `6b022c2e51c688ee3639628551aa5a2d80e5568a`](https://github.com/drevendev/Quillgrain/tree/6b022c2e51c688ee3639628551aa5a2d80e5568a)
  now declares **0.1.0rc5** in `pyproject.toml`. Its README starts with an
  **agent-skill** route (`qg skill install` with `--agent codex` or `--agent claude`),
  **after** installing the engine. This is a different reader promise from
  running deterministic `qg check` alone. The detailed first-run command block
  is still PowerShell-first, with POSIX executable substitutions rather than
  a complete copyable POSIX sequence. Neither a `qg check` output example nor
  evidence of host skill discovery/invocation is present in the inspected
  landing page. These are source observations, **not** failed runtime tests.
- The [Common pack at `263a6bf82f7fb258828e3251d6c72f885deff907`](https://github.com/drevendev/Quillgrain_Voice_Common/tree/263a6bf82f7fb258828e3251d6c72f885deff907)
  now calls itself a **0.6.0 candidate, human review pending**. Its README
  reports targeted R03 checks through Codex as passed; BeautifulRepo did not
  reproduce or independently verify those checks, and the text does not claim
  broad editorial acceptance. The public workflow still pins engine
  `fd15cc3f13ebfc86d5634e3d03e408886f3334a7`, while the Common README
  calls that public-CI engine **0.1.0rc4**. Both README and CI retain
  `--public` for builds. Do not substitute the 0.1.0rc5 engine for the
  workflow's pin without an actual compatibility test.

**Case-design consequence:** there are now **two separate first-success claims**
that should not be conflated. First, demonstrate the *deterministic engine* in
an authorized fresh checkout with observed `doctor`, pack validation/build,
`qg check` output and a missing-input failure, including process exit codes.
Second, if an *agent-skill* route is advertised as working, independently record
Claude Code/Codex version, installed skill files, observed discovery/invocation,
model-provider data implications and any target-file changes. A source README
claim, a Codex check reported by the pack, or an ordinary schema test cannot
stand in for those host observations. Both tracks still require permission to
change the target repos and an actual target-side PR before this becomes a
completed before/after case.

## 2026-11-20: entry point availability in the first-minute path

The engine's [immutable 0.1.0rc5 README](https://github.com/drevendev/Quillgrain/blob/6b022c2e51c688ee3639628551aa5a2d80e5568a/README.md)
has a more precise source-level onboarding gap than the general
PowerShell/POSIX split above. Its very first agent setup block says
`qg skill install --agent codex` or `--agent claude`; the later source
installation creates `.venv` and invokes
`.\.venv\Scripts\qg.exe` on PowerShell, or `.venv/bin/qg` on POSIX,
with **no environment activation step**. A shell that has not added the new
environment's scripts directory to `PATH` cannot rely on bare `qg` finding
that newly installed entry point. A separately installed `qg` could hide
the mismatch rather than prove the new checkout works.

The minimal target-side documentation fix is to show a consistent direct
entry-point path after installation (proposed, **not executed**):

```sh
.venv/bin/qg skill install --agent codex --project PATH_TO_WRITING_PROJECT
```

```powershell
.\.venv\Scripts\qg.exe skill install --agent claude --project PATH_TO_WRITING_PROJECT
```

Alternatively, document activation first and then consistently use bare
`qg`. The paths above are platform examples, **not** evidence that either
host discovered or ran the skill. In a separately authorized, disposable
fresh clone, test both the direct CLI first success and the skill installation
route, recording the exact interpreter/entry-point paths, exit codes and
observed output. Verify actual host discovery/invocation separately. Do
not write the target repository or claim a runtime failure from this
source-only comparison.

This finding is backed by the pinned README and
[Python's venv behavior](https://docs.python.org/3/library/venv.html#how-venvs-work),
reviewed 2026-11-20. The same immutable engine and Common revisions from
2026-11-16 remain the inspected sources; no new target changes, releases,
fresh-clone runs or provider-setting checks are claimed.

## 2026-11-29: a copyable, pinned two-repository trial

The engine and pack heads are unchanged since the November 16 snapshot.
The pack's [validation workflow](https://github.com/drevendev/Quillgrain_Voice_Common/blob/263a6bf82f7fb258828e3251d6c72f885deff907/.github/workflows/validate.yml)
installs its pinned engine using that engine's
[development dependency lock](https://github.com/drevendev/Quillgrain/blob/fd15cc3f13ebfc86d5634e3d03e408886f3334a7/requirements-dev.lock.txt),
then installs the local source with `--no-deps --no-build-isolation`.
The pinned engine's [package metadata](https://github.com/drevendev/Quillgrain/blob/fd15cc3f13ebfc86d5634e3d03e408886f3334a7/pyproject.toml)
confirms version `0.1.0rc4` and the `qg` entry point. This is not the
engine's current rc5 head.

A pack README could expose that same installation path before its bare
`qg` commands. Here is a proposed **Bash** trial for a clean disposable
directory on a POSIX system with Git, Python 3.11 with venv support, and
network access. Review the pinned source and dependencies before running:
package installation and these commands execute target code. They write
two checkouts, a virtual environment and a generated public-demo export
inside a new directory; they do not install an agent skill or publish data.
The directory must not already exist. The subshell stops on a failed command
without changing the calling shell's working directory.

```bash
(
  set -eu
  mkdir quillgrain-common-trial
  cd quillgrain-common-trial
  git clone https://github.com/drevendev/Quillgrain_Voice_Common.git pack
  git -C pack checkout --detach 263a6bf82f7fb258828e3251d6c72f885deff907
  git clone https://github.com/drevendev/Quillgrain.git engine
  git -C engine checkout --detach fd15cc3f13ebfc86d5634e3d03e408886f3334a7
  git -C pack rev-parse HEAD
  git -C engine rev-parse HEAD
  python3.11 -m venv .venv
  .venv/bin/python -m pip install -r engine/requirements-dev.lock.txt
  .venv/bin/python -m pip install --no-deps --no-build-isolation ./engine
  .venv/bin/python -c 'from importlib.metadata import version; print(version("quillgrain"))'
  cd pack
  ../.venv/bin/qg pack validate --pack .
  ../.venv/bin/qg pack build --pack . --language ru --register essay --public --out out/ru/essay
)
```

**Expected, not observed:** the two printed revisions match the checkout
arguments, the installed distribution reports `0.1.0rc4`, validation and
build exit zero, and the public-demo export appears at
`quillgrain-common-trial/pack/out/ru/essay/`. Record actual exit codes,
stdout/stderr and the generated artifact inventory rather than copying this
expectation into a success transcript. Direct virtualenv entry points avoid
accidentally running a globally installed rc5. Version pins in the dependency
file are not a hash-verified supply-chain guarantee.

This is a minimal one-mode first-success proposal, not the complete pack CI:
the workflow also runs composition tests, all eight language/register pairs
and tagged and legacy builds. Bash syntax was checked locally; installation,
CLI output, Windows execution, target CI results and human editorial
acceptance were not verified. No target repository was changed. The reusable
lesson is to pin both sides of a split code/data product and show the reader
the same interpreter, dependency setup and entry point used for validation.

## Observed upstream CI output — reviewed 2026-11-29

The preceding local Bash recipe remains unexecuted by BeautifulRepo. However,
the public Common [PR #13](https://github.com/drevendev/Quillgrain_Voice_Common/pull/13)
provides a real example of what a successful validation looks like.
The [PR validation job](https://github.com/drevendev/Quillgrain_Voice_Common/actions/runs/43709489568/job/132797731940)
ran on 2026-11-15. Its raw log identifies the tested PR merge checkout as
`59620cc2f6f507e4a9c814b94165b3d805584af2` (PR head
`4e74f008405e9a98f530cdf4d5ccb3ee6a4a30d0`), not the final merged
pack revision `263a6bf82f7fb258828e3251d6c72f885deff907` in the local
recipe. The log records Python 3.11.18, engine checkout
`fd15cc3f13ebfc86d5634e3d03e408886f3334a7` and successful installation
of Quillgrain 0.1.0rc4.

For `qg pack validate --pack .`, the observed JSON output was:

```json
{"corpus_validation": "NOT_REQUESTED", "packs": ["quillgrain.common"], "status": "VALID"}
```

The same job reports 17 successful composition tests and eight successful
standard public builds. The second build in its logged loop is Russian essay
(`ru/essay`); the following is a **selected-field excerpt**, not the
complete output:

```json
{
  "build_id": "7e6af850dbbeab814de152db85f4cc0c0a3c16b287fcd492c2d5f44dde3fdaa4",
  "codepoints": 6023,
  "status": "BUILT",
  "visibility": "public"
}
```

The [separate push job](https://github.com/drevendev/Quillgrain_Voice_Common/actions/runs/43709485451/job/132797719110)
also succeeded and its log reports the same eight standard build IDs, plus
three additional tagged or legacy build IDs matching the PR job. This is
observed repeatability of reported build identifiers, not an independent
byte comparison of generated files. Both jobs emit warnings that Common
0.6.0 remains a candidate awaiting human review; retain that qualification
when showing the success output.

**Transferable README pattern:** put a short, observed success excerpt next
to the command, link the job that produced it, identify the tested source
and dependency revisions, and say which validation was *not* requested.
Do not call a historical CI log an independent clean-clone result, a test
of a later merged revision, or evidence of editorial quality. No new
upstream execution, failure-path test, artifact download or target change
was performed for this review.

## Observed engine CI output — reviewed 2026-12-02

The engine's [PR #42](https://github.com/drevendev/Quillgrain/pull/42)
also supplies a concrete first-success receipt. Its
[synthetic-check workflow](https://github.com/drevendev/Quillgrain/actions/runs/43709040138)
ran on 2026-11-15. Both the [Python 3.11 job](https://github.com/drevendev/Quillgrain/actions/runs/43709040138/job/132796400281)
and [Python 3.14 job](https://github.com/drevendev/Quillgrain/actions/runs/43709040138/job/132796400126)
logged checkout `92c76121bee00f0e0ff1f6d17a3798ba9c9d700c` (the
synthetic PR merge checkout, not PR head
`698cc6698758c209f5c51712ec2deae508195da9` or the final merged engine
revision). Both installed Quillgrain 0.1.0rc5 and reported 203 passing Python
tests. Both completed the following two workflow steps successfully:

```sh
qg pack build --pack examples/synthetic/common --register essay --public --out out/demo
qg check --draft examples/synthetic/draft.md --context out/demo/context.json --out out/check.json
```

This is the observed stdout from the check step in both jobs, reformatted
for readability without changing the values:

```json
{
  "coverage": {
    "executed_rule_ids": ["synthetic.no-unshipped"],
    "human_review_rule_ids": ["synthetic.clarity"],
    "mechanical_coverage": "EXECUTED",
    "unavailable_character_rule_ids": [],
    "voice_quality": "NOT_MEASURED"
  },
  "findings": 0,
  "human_review_checks": 1
}
```

**How to present this first success:** show the mechanical coverage and the
remaining human check alongside the zero finding count. Zero findings is
not proof of prose quality. The job reports success for the command, but
the log does not print a separate numeric process exit code or the contents
of `out/check.json`; this excerpt is stdout, not that file. The build step
also reports a synthetic demonstration with no author claim.

Unlike the earlier Common pack receipt, this run uses the engine's bundled
synthetic pack and rc5, not the separate Common pack's rc4 dependency pin.
Both logs support the same bounded engine result; neither establishes a
fresh reader-side clone, a missing-context failure transcript, a model-host
skill invocation, or the current private reporting capability. No target
repository was edited or executed by BeautifulRepo during this review.

## Failure-path evidence and a reader-side probe — reviewed 2026-12-04

The earlier PR-merge checkout is not the only evidence for rc5. The
[upstream push workflow](https://github.com/drevendev/Quillgrain/actions/runs/43710229959)
on 2026-11-15 also ran against the exact engine revision
`6b022c2e51c688ee3639628551aa5a2d80e5568a`. Both its
[Python 3.11 job](https://github.com/drevendev/Quillgrain/actions/runs/43710229959/job/132799972850)
and [Python 3.14 job](https://github.com/drevendev/Quillgrain/actions/runs/43710229959/job/132799973002)
logged that checkout, installation of rc5, 203 passing Python tests and the
same synthetic check summary shown above.

The pinned [CLI regression](https://github.com/drevendev/Quillgrain/blob/6b022c2e51c688ee3639628551aa5a2d80e5568a/tests/test_cli.py#L5-L19)
asserts a return value of 5 from `main()` when **both** the draft and context
are missing. It is an in-process test, not a subprocess transcript. Its
earlier stderr assertions concern the conflict path, not this missing-input
call. The green suite supports this bounded test coverage; it does not prove
that a valid draft with only its context missing preserves an existing report.

For that distinct reader-facing negative case, the pinned
[CLI implementation](https://github.com/drevendev/Quillgrain/blob/6b022c2e51c688ee3639628551aa5a2d80e5568a/src/quillgrain/cli.py#L323-L347)
reads both inputs before writing the report;
[its exception handler](https://github.com/drevendev/Quillgrain/blob/6b022c2e51c688ee3639628551aa5a2d80e5568a/src/quillgrain/cli.py#L370-L387)
maps an I/O error to exit 5 and a fixed diagnostic.

Here is a proposed POSIX Bash probe, **not an observed execution**. Use only a
disposable checkout of that exact engine revision, after reviewing its code
and dependencies, installing it in `.venv` and successfully running the
bundled synthetic build and check shown above with direct virtualenv entry
points. Do not use a private draft. The probe copies the existing synthetic
report into a fresh directory, captures both streams, and compares report
bytes without modifying the original report.

```bash
(
  set -eu
  test -f out/check.json
  probe=$(mktemp -d out/missing-context.XXXXXXXX)
  cp out/check.json "$probe/check.json"
  if .venv/bin/qg check --draft examples/synthetic/draft.md \
      --context "$probe/absent.json" --out "$probe/check.json" \
      >"$probe/stdout.txt" 2>"$probe/stderr.txt"; then
    status=0
  else
    status=$?
  fi
  printf 'exit=%s\n' "$status"
  cat "$probe/stdout.txt" "$probe/stderr.txt"
  test "$status" -eq 5
  test ! -s "$probe/stdout.txt"
  test "$(cat "$probe/stderr.txt")" = IO_OR_RUNTIME_ERROR
  cmp out/check.json "$probe/check.json"
  printf 'Existing report unchanged; evidence: %s\n' "$probe"
)
```

The expected assertions are derived from source, not a recorded failure
transcript. Bash syntax was checked, but the engine was not executed for this
probe. Keep the captured files for review; a failed assertion is a finding,
not a reason to rewrite the expected output. The transferable pattern is to
show one successful command and one isolated failure with the actual process
status, both streams and a check for unintended output changes. Suite-level
success is not a substitute for that reader-facing transcript. No target
repository change, live reporting-route verification or completed before/after
case is claimed.

## Distribution evidence is not an installed first run — reviewed 2026-12-07

The same exact-revision [push workflow](https://github.com/drevendev/Quillgrain/actions/runs/43710229959)
provides a different, useful receipt after the synthetic CLI check. The pinned
[workflow source](https://github.com/drevendev/Quillgrain/blob/6b022c2e51c688ee3639628551aa5a2d80e5568a/.github/workflows/ci.yml)
builds a wheel and source distribution, then runs a local public-content audit.
Both the [Python 3.11 log](https://github.com/drevendev/Quillgrain/actions/runs/43710229959/job/132799972850)
and [Python 3.14 log](https://github.com/drevendev/Quillgrain/actions/runs/43710229959/job/132799973002)
contain these two output lines from separate steps:

```text
Successfully built quillgrain-0.1.0rc5.tar.gz and quillgrain-0.1.0rc5-py3-none-any.whl
PUBLIC_AUDIT_OK 336
```

The pinned [audit implementation](https://github.com/drevendev/Quillgrain/blob/6b022c2e51c688ee3639628551aa5a2d80e5568a/scripts/audit_public.py)
counts scanned file entries across the source tree and both archives, not
336 distinct paths or 336 tests. It checks allowed source locations and
certain denied path components, rejects tar links and supports caller-supplied
private canaries. The workflow does not pass the optional canary file.
A green audit therefore does not establish that arbitrary secrets are absent
or that every required demo input ships in each archive.

For a README or release review, keep these three claims separate:

| Claim | Evidence from this run | What remains to verify |
| --- | --- | --- |
| The documented checkout command works | Editable installation and synthetic CLI output in both jobs | Independent clean-reader run and failure path |
| Distribution files can be built and scanned | Both archive names and the aggregate audit count in both logs | Exact member inventory, hashes and required-file coverage |
| The distributed CLI works | Not exercised by this workflow | Install the exact wheel in a fresh environment outside the source checkout, run the advertised command and inspect its output and exit status |

The final row is especially important when examples live outside the import
package: an editable installation can make a command succeed using checkout
files that a wheel consumer never receives. If a demo requires separate
example files, document how a wheel consumer obtains them; do not imply that
a wheel contains the checkout's examples.

**Practical acceptance:** record the source SHA and archive digest, check
the required demo inputs against the actual delivery path, install the
built wheel (not an editable checkout) in a disposable environment, and run
the documented synthetic command from outside the source directory. Retain
stdout, stderr and the process status. These are proposed checks, not a
successful wheel-install transcript. The Actions artifact inventory for the
cited run returned no entries on December 7, so no archive bytes, report
artifact or wheel installation could be verified here. No package was
published or target code executed by BeautifulRepo.
