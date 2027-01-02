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

## Test filenames that look like options

A command can exit successfully without doing the work advertised in a README.
Spaces in paths and leading dashes are two different argument-boundary problems:
shell quoting preserves one argument, while an option terminator (if supported
by the CLI) tells its parser to treat the remaining arguments as operands.

From the repository root in Bash, prepare a disposable copy of Rowcount and two
synthetic inputs. This setup writes only into a new temporary directory:

```bash
demo=$(mktemp -d) &&
cp examples/cli-starter/rowcount.py "$demo/" &&
(cd "$demo" &&
  printf 'name\nfictional\n' > 'sample data.csv' &&
  printf 'name\nfictional\n' > ./--help)
```

Continue only if setup succeeded. In a regular interactive Bash shell (without
automatic exit on error), compare these invocations from the same directory:

```bash
(cd "$demo" && python rowcount.py sample data.csv)
echo "$?"
(cd "$demo" && python rowcount.py "sample data.csv")
echo "$?"
(cd "$demo" && python rowcount.py --help)
echo "$?"
(cd "$demo" && python rowcount.py -- --help)
echo "$?"
(cd "$demo" && python rowcount.py ./--help)
echo "$?"
```

Observed with Bash 5.2.37 and Python 3.13.5 on Linux on **2026-12-18**:

| Input form | Exit | Observable result |
| --- | --- | --- |
| `sample data.csv` (unquoted) | 2 | Usage error on stderr; empty stdout |
| `"sample data.csv"` | 0 | `Data rows: 1` |
| `--help` | 0 | Help text, not a row count |
| `-- --help` | 0 | `Data rows: 1` |
| `./--help` | 0 | `Data rows: 1` |

The three counting successes also had empty stderr. In particular, quoting
`--help` alone would not turn it into a filename: the shell removes quotes
before passing arguments. For this parser, an option terminator or an explicit
relative path distinguishes the actual file from the help option.
Remove the disposable directory when finished. Do not copy the synthetic
filenames or the parser's behavior into claims about an unrelated CLI.

Use fixed argument arrays in automated tests, and assert the expected output
as well as the status. The [Rowcount tests](https://github.com/drevendev/BeautifulRepo/blob/master/tests/test_cli_starter.py)
cover the literal space-containing operand, help-option collision and both
ways to pass the filename. These argument-array checks are not shell-quoting
tests. The local Bash experiment is separate; PowerShell and Windows shell
behavior were not tested.

Primary reference reviewed **2026-12-18**:
[Python argparse: arguments containing `-`](https://docs.python.org/3/library/argparse.html#arguments-containing).
Other parsers can have different option conventions; verify the specific command
you document rather than treating `--` as universally supported.

## Preserve shell-script line endings across checkouts

A clean Git status does not guarantee that a documented direct shell invocation
will work. Git can materialize CRLF line endings from an LF index, including
the carriage return in a POSIX shebang's interpreter path. A fresh clone can
then fail before the script runs.

Try this synthetic experiment in Bash on Linux with Git and a POSIX shell.
It creates three clones of a tiny local repository in a new temporary directory,
uses only local Git configuration and leaves that directory for inspection.
Run with trusted Git configuration; no existing project is modified.

~~~bash
(
  set -eu
  demo=$(mktemp -d)
  cd "$demo"
  git init -q source
  git -C source config user.name 'Synthetic example'
  git -C source config user.email 'example@example.invalid'
  git -C source config core.autocrlf false
  printf '#!/bin/sh\nprintf "Ready\\n"\n' > source/try.sh
  chmod +x source/try.sh
  git -C source add try.sh
  git -C source commit -qm 'Synthetic first command'
  git clone -q -c core.autocrlf=false source lf
  git clone -q -c core.autocrlf=true source crlf
  test "$(git -C lf rev-parse HEAD)" = "$(git -C crlf rev-parse HEAD)"
  test -z "$(git -C lf status --porcelain)"
  test -z "$(git -C crlf status --porcelain)"
  git -C lf ls-files --eol -- try.sh
  git -C crlf ls-files --eol -- try.sh
  test "$(cd lf && ./try.sh)" = Ready
  if (cd crlf && ./try.sh); then
    printf '%s\n' 'Unexpected success; inspect the platform.' >&2
    exit 1
  fi
  printf '*.sh text eol=lf\n' > source/.gitattributes
  git -C source add .gitattributes
  git -C source commit -qm 'Require LF for shell scripts'
  git clone -q -c core.autocrlf=true source fixed
  git -C fixed ls-files --eol -- try.sh
  test "$(cd fixed && ./try.sh)" = Ready
  test -z "$(git -C fixed status --porcelain)"
  printf '%s\n' 'Line-ending trial passed.'
)
~~~

**Observed 2027-01-02 on Linux, Git 2.47.3:** both initial clones had the
same HEAD and clean status. The EOL inventory reported index/working-tree
pairs LF/LF and LF/CRLF respectively. The LF script printed Ready; the
CRLF direct invocation failed with an interpreter-not-found diagnostic.
The third clone, at the new revision with the tracked attribute, reported
LF/LF and printed Ready despite its local autocrlf setting.

For a real CLI, inspect the affected path using
`git ls-files --eol -- path/to/script.sh` and
`git check-attr text eol -- path/to/script.sh`.
If LF is necessary for the documented interpreter, prefer a scoped tracked
attribute and verify the actual command in a fresh clone. Existing files may
need deliberate normalization; review that diff separately and do not
rewrite binary assets or change contributors' global Git configuration.
Do not infer that every CRLF file is defective or that an LF inventory
establishes executable permissions, interpreter availability or command success.

Primary references reviewed **2027-01-02**:
[Git attributes](https://git-scm.com/docs/gitattributes) and
[Git ls-files](https://git-scm.com/docs/git-ls-files).
The experiment does not test Windows, macOS, other shells, hosted CI or Rowcount.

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

## Test the installed wheel away from the checkout

A successful source command and a successful wheel build can both hide missing
runtime resources. Verify the actual installed entry point from an unrelated
working directory in a fresh virtual environment, not an editable install.

Here is a deliberately broken, synthetic Python example. In a disposable
directory, create `source/br_demo/__init__.py` with:

```python
from importlib.resources import files

def main():
    print(files(__package__).joinpath('sample.txt').read_text(encoding='utf-8').strip())
```

Create `source/br_demo/sample.txt` containing `sample OK` and a newline, and
`source/pyproject.toml` containing:

```toml
[build-system]
requires = ["setuptools", "wheel"]
build-backend = "setuptools.build_meta"
[project]
name = "br-demo"
version = "0.1.0"
[project.scripts]
br-demo = "br_demo:main"
[tool.setuptools]
packages = ["br_demo"]
include-package-data = false
```

From the disposable directory, using a POSIX shell and a Python environment
with pip, setuptools and wheel already installed, run:

```bash
(cd source && python -c 'from br_demo import main; main()')
python -m pip --isolated wheel --no-index --no-deps --no-build-isolation --wheel-dir wheels ./source
python -m venv broken
broken/bin/python -m pip --isolated install --no-index --no-deps wheels/br_demo-0.1.0-py3-none-any.whl
mkdir empty
(cd empty && ../broken/bin/br-demo)
```

The source invocation prints `sample OK`, and the build and install succeed.
The last command, however, fails with `FileNotFoundError`, empty stdout and
exit status 1. This is an intentional failure; inspect it before proceeding.
Append the following explicit resource declaration to `source/pyproject.toml`:

```toml
[tool.setuptools.package-data]
br_demo = ["sample.txt"]
```

Build to a different directory and install into a second fresh environment:

```bash
python -m pip --isolated wheel --no-index --no-deps --no-build-isolation --wheel-dir fixed-wheels ./source
python -m venv fixed
fixed/bin/python -m pip --isolated install --no-index --no-deps fixed-wheels/br_demo-0.1.0-py3-none-any.whl
(cd empty && ../fixed/bin/br-demo)
fixed/bin/python -m pip check
```

Observed on **2026-12-07 UTC** in Linux with Python 3.13.5, pip 25.1.1,
setuptools 82.0.1 and wheel 0.46.3: the repaired entry point printed
`sample OK` and exited 0; `pip check` reported no broken requirements.
The synthetic project has no runtime dependencies. The offline flags and
disabled build isolation are appropriate for this controlled example with
preinstalled build tools; they are not a general production build recipe.
For real packages, install reviewed dependencies from the intended source,
use an isolated build with pinned build requirements, record the exact artifact
identity and check the promised result rather than just `--help`. A real release
may also need separate sdist, Windows and published-artifact verification.
No package was published; Windows and remote installation were not tested.

Primary references reviewed 2026-12-07 UTC:
[Python Packaging User Guide: source versus flat layout](https://packaging.python.org/en/latest/discussions/src-layout-vs-flat-layout/),
[pip: installing from local packages](https://pip.pypa.io/en/stable/user_guide/#installing-from-local-packages),
and [setuptools: package data](https://setuptools.pypa.io/en/stable/userguide/datafiles.html).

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
