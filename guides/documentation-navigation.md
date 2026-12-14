# Make repository documentation navigable by task

A repository can have working links and still be difficult to use. A newcomer
may reach a page called “Reference” but not the command that produces a first
result. An experienced user may be forced through a tutorial just to find an
option. Treat navigation as **reader decisions**, not a directory listing.

This recipe is for GitHub repositories with multiple Markdown pages. It does
not require a new documentation generator, hosted site, or folder hierarchy.

## Start with four reader questions

Write down four *hypotheses* about likely visitors; observe actual readers
before claiming that navigation works:

1. **First result:** Where can I run a small example, and what should I see?
2. **Next task:** Where can I solve an existing problem without starting over?
3. **Exact answer:** Where are the options, schema, errors, and limitations?
4. **Trust and help:** Where are project status, support, and contribution routes?

Choose a primary destination for each supported task. If one is unavailable,
say so instead of inventing a page. [Diátaxis](https://diataxis.fr/start-here/)
is a useful *editorial lens*, not a required directory structure: tutorials
teach by doing; how-to guides solve tasks; references describe exact facts;
explanations explore why. Reviewed 2026-11-23.

## Two layers, two jobs

**Root README:** one promise, an observable result, prerequisites, and a short
choice of next routes. Do not bury the first command under a file inventory.

**Documentation index:** task names, useful destinations, and one-sentence
outcomes. Link the index from the README and link back. Start with the
[editable docs index](../templates/DOCS_INDEX.template.md), not another
copy of a long README.

Consider a *fictional* CLI repository:

```text
README.md
docs/
  README.md
  quickstart.md
  how-to/retry-failed-import.md
  reference/cli.md
  explanation/import-model.md
CONTRIBUTING.md
```

“Documentation: guides, CLI, concepts” forces people to guess. Instead, a
root README can show the actual decisions:

```markdown
- [Run a sample import](docs/quickstart.md) — produces a local report.
- [Retry a failed import](docs/how-to/retry-failed-import.md) —
  diagnose an existing run without repeating the tutorial.
- [CLI options and exit codes](docs/reference/cli.md) — exact behavior.
- [Why imports are staged](docs/explanation/import-model.md) —
  design rationale, not step-by-step instructions.
```

These paths and outcomes are **illustrative**, not real BeautifulRepo features
or tested commands. Create and verify the destination files before adopting
this copy.

## Keep the route working

- Prefer **relative links** between files in the same repository. From
  `docs/README.md`, link to `quickstart.md`, not `docs/quickstart.md`.
- Use link names that make sense out of context: “CLI options and exit codes”
  beats “read more.”
- Give pages one primary job; split a tutorial from the parameter reference
  only when doing so eliminates actual reader friction.
- Keep heading text stable where other pages link to its fragments. GitHub's
  automatic outline is useful, but repeated headings can change fragment IDs.
- Add a return path from deep reference pages to the index or a related task.
- Put supported environments and untested cases next to their commands.
  Never present an abandoned discussion channel as live support.
- Small repositories can use only a README and one guide. Extra layers are
  not inherently better.

GitHub documents README discovery order, relative paths, headings and section
links in [About READMEs](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes).
[Write the Docs' principles](https://www.writethedocs.org/guide/writing/docs-principles/)
emphasize discoverability and directly addressable sections. Both reviewed
2026-11-23.

## Keep dated evidence links stable

A changing observation date belongs in the section body, not in a heading
that other pages link to. Prefer `## Evidence map` and a separate
`**Updated:** YYYY-MM-DD` line. The ordinary heading remains available in the
GitHub outline and the fragment stays the same when the date changes.

A real example: [PR #605](https://github.com/drevendev/BeautifulRepo/pull/605/files)
changed a dated Quillgrain evidence-map heading from December 4 to December 7,
2026. Its case index needed a matching fragment correction. The
[current evidence map](../case-studies/quillgrain.md#evidence-map) now uses a
stable heading and keeps the two known dated fragments as compatibility anchors:
[December 4 evidence map](../case-studies/quillgrain.md#evidence-map--updated-2026-12-04)
and [December 7 evidence map](../case-studies/quillgrain.md#evidence-map--updated-2026-12-07).
Both links target the same current section, not separate historical snapshots.

For an existing link migration:

1. Search the tracked documentation for the old fragment (for example,
   `git grep -n -F -- 'evidence-map--updated-2026-12-07'`). Review matches in
   context; this does not find links in other repositories or bookmarks.
2. Change the heading and update maintained incoming links in the same patch.
   For known legacy fragments, a unique HTML named anchor immediately before
   the heading can keep the destination reachable. Do not duplicate names.
3. Run the local fragment check and follow both old and new URLs in the rendered
   candidate before claiming navigation works. Keep the compatibility anchors
   until there is an explicit reason to retire them.

GitHub documents generated section links and custom named anchors in its
[basic writing and formatting guide](https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax#section-links)
(reviewed 2026-12-07). Named anchors do not appear in the automatic outline;
this is GitHub-specific guidance, not a guarantee about other renderers.

## Keep version-specific routes separate from current guidance

A working link can still send a reader to the wrong version. Use three
distinct destinations:

- **Navigation within a checkout:** relative links to the matching guide or
  example. Avoid sending a reader of an older release to `master` just to
  find the commands for that release.
- **Current maintained guidance:** a clearly labelled moving branch or
  documentation index, when the reader explicitly wants the current state.
- **Evidence of an earlier observation:** a full-commit permalink to the
  inspected file, plus the observation date and any execution limitations.

GitHub's [permalink guidance](https://docs.github.com/en/repositories/working-with-files/using-files/getting-permanent-links-to-files)
and [relative-link guidance](https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax#relative-links)
were reviewed 2026-12-14. The `y` shortcut converts a GitHub file view to a
commit-specific URL. A permalink fixes the source version, not its continued
availability, access permissions or correctness.

### Real example: a command that belongs to a newer checkout

On 2026-12-14, the GitHub file API returned the README at BeautifulRepo's
`v0.2.0` commit [`4f06f26`](https://github.com/drevendev/BeautifulRepo/blob/4f06f26ccef6e8b28d77c71633482b7a1a68518a/README.md)
but returned 404 for `tools/audit_bundle.py` at that same commit. The file
was retrieved successfully at the separately reviewed development commit
[`e494a0d`](https://github.com/drevendev/BeautifulRepo/blob/e494a0d5be90dd718db4a25e777aba8abc295ecf/tools/audit_bundle.py).
The [current first-run route](../README.md#working-proof) explicitly identifies
the development pin. Do not copy its combined-audit command into instructions
for the older Action or label the development source as a new release.

### Verify the documented file in both snapshots

In a trusted local Git checkout already containing the two commits, use
the following read-only Bash commands. They inspect committed tree entries,
not an untracked file in the current working directory:

```sh
old=4f06f26ccef6e8b28d77c71633482b7a1a68518a
new=e494a0d5be90dd718db4a25e777aba8abc295ecf
git --no-replace-objects rev-parse --verify "$old^{commit}" &&
git --no-replace-objects rev-parse --verify "$new^{commit}" &&
printf 'OLD %s\n' "$old" &&
git --no-replace-objects ls-tree --full-tree "$old" -- tools/audit_bundle.py &&
printf 'NEW %s\n' "$new" &&
git --no-replace-objects ls-tree --full-tree "$new" -- tools/audit_bundle.py
```

Check both resolved IDs and the exit status of the entire chain. The `OLD`
and `NEW` headings identify which tree each subsequent entry belongs to.
For this example, expect no entry under `OLD` and a regular-file blob entry
under `NEW` (`100644` or `100755`). If a
commit is missing or a command fails, the comparison is **unavailable**;
do not interpret missing output as proof of absence. An entry with mode
`120000` (symlink), `160000` (submodule) or `040000` (tree) is not evidence
of an ordinary checked-in script. A regular-file entry still does not
prove execution or compatibility.

The command pattern was exercised with Git 2.47.3 in a disposable synthetic
repository on 2026-12-14: absent/present, reversed present/absent, both
present, both absent, and a missing commit rejected. The labelled output
identified each tree correctly in all four valid comparisons. The exact BeautifulRepo revisions above were
inspected through the GitHub file API, not a local clone or a rendered-page
trial. See [git ls-tree](https://git-scm.com/docs/git-ls-tree) for output
semantics and the [release notes guide](release-notes.md) for publication
and version-evidence boundaries.

Before publishing a version-specific navigation change, record the intended
reader version, exact destination revision, relevant file or anchor, and
first-command result (or **NOT TESTED**). Follow the route from the older
and newer rendered pages separately. A current-branch link check alone cannot
validate either historical route.

## Record a navigation walkthrough

Give an unfamiliar reader a **task**, not a page name. Start at the repository
root; observe their route. A compact record looks like:

```text
Task: Find the first executable example
Starting page: root README
Observed path: README → examples index → example README
Outcome: found command / unable to locate / NOT TESTED
Obstacle: exact link text or missing destination
Smallest change: rename a link or add one bridge
Verification: follow the new route on rendered GitHub
```

This is a *recording template*, not evidence that a trial occurred. Preserve
the date, inspected revision and browser/viewport. Distinguish author
self-review from independent newcomer testing. Neither successful mouse
navigation nor valid Markdown establishes keyboard or screen-reader usability.

## Check links without claiming usability

From a pinned BeautifulRepo checkout beside a target checkout, run:

```sh
python -I tools/docs_links.py --root ../target-repo
python -I tools/html_navigation.py --root ../target-repo
```

The [offline tools](../tools/README.md) check supported **local destinations
and fragments**. They do not fetch external URLs, prove that every page is
discoverable, validate hosted-site navigation, or observe user comprehension.
A clean run is not a navigation PASS.

BeautifulRepo itself illustrates layered routes:
[the first-screen chooser](../README.md#start-here) leads to a
[working-example index](../examples/README.md),
[case-study index](../case-studies/README.md) and
[tool reference](../tools/README.md). Those are inspected source paths, not
independently verified visitor journeys.

## Acceptance checklist

- The README identifies a useful first result with an honest prerequisite.
- The index names real tasks and answers, not only document categories.
- Promised destinations exist at the revision under review.
- Deep pages offer a return route and a meaningful next action.
- Local link/fragment checks pass on the changed checkout.
- A rendered-page task walkthrough is recorded, or explicitly **NOT TESTED**.
- No installation, host-rendering, mobile, or accessibility result is claimed
  solely because Markdown links are correct.

The outcome is a person reaching the right answer, not a beautiful directory
tree.
