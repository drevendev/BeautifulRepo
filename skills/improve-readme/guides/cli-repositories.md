# Make a command-line repository easy to try

A CLI project is judged in the terminal. A striking banner can attract attention, but
readers need to know **what command to run, what it does, and whether it worked**. This
starter kit is for maintainers writing a README for a CLI tool, including one that has
not shipped a distributable package yet.

## The first screen: promise → command → result

Show a specific outcome before a feature inventory. Prefer a deterministic,
copyable command using safe sample data and include representative stdout or an artifact
that can be inspected. State the working directory and prerequisites; commands copied
from a README fail when they silently depend on a maintainer's environment.

Our [working Rowcount example](https://github.com/drevendev/BeautifulRepo/blob/master/examples/cli-starter/README.md) follows this pattern:

```bash
python examples/cli-starter/rowcount.py examples/cli-starter/sample.csv
```

```text
Data rows: 3
```

Those bytes are backed by an actual script, input file and black-box tests in this
repository. The script is a **documentation demo**, not a separately distributed tool.

The [CLI regression](https://github.com/drevendev/BeautifulRepo/blob/master/tests/test_cli_starter.py) also reads the **actual first-run
command and expected-output fences** from that README. It permits only the reviewed
fixed command, then compares live stdout and exit status with the documented text;
changing the fenced command or output-changing behavior without matching evidence
will fail the contract. Do not
blindly execute README shell snippets in CI: parsing and running arbitrary
contributor-supplied commands would cross a different trust boundary. This
fixed-argv check cannot verify packaging, arbitrary command examples, or OS coverage.

## Give readers a safe failure to recognize

A happy-path transcript alone does not show how a caller can tell whether a
command failed. For a read-only CLI, a checked-in synthetic invalid input is
often safer and more reproducible than a missing path, revoked credential or
unavailable network service.

The [Rowcount negative example](https://github.com/drevendev/BeautifulRepo/blob/master/examples/cli-starter/README.md#try-a-known-failure)
uses an otherwise valid CSV with one short record after a valid data row.
Its documented diagnostic, empty stdout and exit code 1 distinguish a failed
count from a valid partial-looking result. A fixed-argv test checks the
actual README fences and all three observable results.

For your own project, choose an error that the application controls, link the
small input fixture, state the expected output stream and exit code, and
explain how the reader can correct the input. Avoid promising exact wording
for operating-system or translated errors unless you control those messages.
A deterministic negative example does not establish that all failure modes
are handled or that an interactive terminal is accessible.

## Preserve the command's failure when recording a demo

A terminal transcript can look successful even when the program failed.
For example, piping a command through `tee` to capture a README demo
can hide the producer's nonzero exit status: Bash normally returns the
last command's status. The existence of a log is not success evidence.

Try this deliberately failing **synthetic** example in Bash, from a new
disposable directory with Python and `tee` available. It writes only
`demo.log` in that directory. The subshell keeps the option change local.

```bash
(set +o pipefail; python -c 'print("partial result"); raise SystemExit(7)' | tee demo.log)
echo "$?"
(set -o pipefail; python -c 'print("partial result"); raise SystemExit(7)' | tee demo.log)
echo "$?"
```

With Bash 5.2.37 and Python 3.13.5 on Linux (observed **2026-12-07**),
both runs printed `partial result`, but the first status was **0**
and the second **7**. A positive control using
`python -c 'print("complete result")'` in the same pipefail-enabled
pipeline returned 0. The examples demonstrate status handling, not a
defect in Rowcount. The two diagnostic commands assume an interactive
shell without automatic exit-on-error; in CI, allow a genuine failure
to fail the step instead of appending an unconditional successful command.

For an actual quickstart, prefer checking the direct command's exit code
and its expected stdout/stderr separately. When logging a pipeline in
Bash, enable `pipefail` and propagate its status; the status is from the
rightmost failed command, not necessarily the producer. Inspect the
individual stages when attribution matters. In a portable Python test,
use fixed arguments with `subprocess.run(..., capture_output=True)` and
assert the child's `returncode` and output separately; do not execute
arbitrary README text. A zero status alone does not establish correct
output. Do not copy credentials or sensitive paths into a public transcript.

Primary references reviewed **2026-12-07**:
[Bash pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html)
and [Python subprocess](https://docs.python.org/3/library/subprocess.html#subprocess.run).
The Bash example was tested locally; PowerShell, other shells and hosted
CI execution of these exact commands were not tested.

## A reader's decision path

1. **Can it solve my problem?** Say what goes in, what comes out, and a major limitation.
2. **Can I try it safely?** Give a short offline or sample-data path, prerequisites and
   platform assumptions. Identify commands that write files, access a network, or send data.
3. **How do I install it?** Give only methods you maintain and verify: source checkout,
   package manager or published binaries. A source command is not an installation claim.
4. **How do I operate it?** Show `--help` discovery, exit status conventions and where
   errors go. Document configuration, destructive options and output formats.
5. **Can I trust the instructions?** Test the quickstart against the documented revision,
   label untested platforms, and link issue, contribution, security and license information.

## Installation claims require evidence

A Python command-line application **can** be packaged with a console-script entry point,
then installed in an isolated environment with `pipx`, as shown by the Python Packaging
User Guide. That does not make `pipx install some-name` a valid instruction for an
unpublished project. Similarly, binary downloads, Homebrew and WinGet lines should link
to *real*, maintained distribution artifacts—not hypothetical availability.

Choose one verified happy path before listing every possible installer. Show the
supported Python/runtime version or OS, required external services, and the expected
command name. If this is a source-only project, say so openly and provide the direct
checkout invocation. For platform-specific instructions, indicate which commands were
actually exercised.

## Make the installed entry point reachable

A source install inside a Python virtual environment puts its console scripts
under `.venv/bin/` (POSIX) or `.venv\Scripts\` (Windows). Creating and
installing into that environment does **not** automatically add the directory to
the reader's shell `PATH`. Either invoke the installed script by its full
relative path or document explicit activation before introducing a bare command
name. Keep that decision consistent for the first command *and* later subcommands.
A different globally installed tool with the same name can otherwise conceal an
unreproducible first run.

The [Quillgrain source-only case](https://github.com/drevendev/BeautifulRepo/blob/master/case-studies/quillgrain.md) shows this
specific documentation gap at a pinned revision: its first `qg skill install`
example uses bare `qg`, while the later virtualenv install path uses
platform-qualified executables without an activation step. This is a source
finding, **not** an observed failed installation. See
[Python's virtual-environment documentation](https://docs.python.org/3/library/venv.html#how-venvs-work)
(reviewed 2026-11-19 UTC) for activation and direct script execution.

## CLI documentation quality review

- [ ] The opening sentence describes a concrete result and intended reader.
- [ ] The first command works from a stated directory and uses non-sensitive input.
- [ ] Input, stdout/stderr, created files and exit statuses are described accurately.
- [ ] The tool's `--help` agrees with the README and includes meaningful flags.
- [ ] Error examples do not leak paths, secrets, tokens or internal stack traces.
- [ ] Install/update/uninstall instructions correspond to available artifacts.
- [ ] Destructive and network behavior is called out *before* the command.
- [ ] Terminal screenshots have equivalent text; color is not the sole status cue.
- [ ] Quickstart tests are run in CI, and unsupported systems are labeled—not inferred.
- [ ] LICENSE, contribution route and maintenance limitations are findable.

The kit's [working README](https://github.com/drevendev/BeautifulRepo/blob/master/examples/cli-starter/README.md) and
[test suite](https://github.com/drevendev/BeautifulRepo/blob/master/tests/test_cli_starter.py) can be adapted without copying brand assets.
The general [repository checklist](../checklists/repository.md) complements this
CLI-specific review.

## Sources and boundaries

Reviewed **2026-10-08**:

- [GitHub: About READMEs](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes) recommends reader-first onboarding and portable relative links.
- [Python Packaging User Guide: Creating and packaging command-line tools](https://packaging.python.org/en/latest/guides/creating-command-line-tools/) distinguishes a source tree, console scripts and installable distributions.
- [Python Packaging User Guide: Installing standalone command-line tools](https://packaging.python.org/en/latest/guides/installing-stand-alone-command-line-tools/) explains isolated `pipx` installs and environment considerations.
- [GitHub CLI](https://github.com/cli/cli) provides a real, mature example separating a short promise, installation options, manual and contributing path. Its particular release channels are **not** assumed for other projects.

This is an original documentation pattern plus a local executable example, not a
cross-platform installer test, software supply-chain audit or endorsement of a CLI
framework. No external commands were executed to create the example.
