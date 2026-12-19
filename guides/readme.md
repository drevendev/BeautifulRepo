# Design a README around a result

The front page is an invitation and a decision aid. Detailed reference belongs one link
away. A strong visual identity can help, but it cannot replace a comprehensible example.

## A practical order

1. **Promise:** what the project does, for whom, and what makes it useful.
2. **Result:** one representative example, with enough explanation to judge relevance.
3. **First success:** prerequisites, commands and the result the reader should see.
4. **Navigation:** documentation, examples, troubleshooting and important limitations.
5. **Participation and trust:** status, contribution route, maintenance expectations and license.

This is a starting pattern, not a universal law. A research dataset needs provenance and
schema before installation; a library benefits from an import example; a knowledge
collection should provide a reading path rather than inventing an install command.

## Before and after

**Before:** “An awesome, powerful, next-generation utility with lots of features.”

**After:** “Compare two CSV exports and produce a row-level change report without
uploading either file.”

The second sentence is a fictional wording example, not a claim about BeautifulRepo's
features. It identifies a concrete outcome and a useful boundary without unsupported
superlatives. Follow it with representative input and output, not another slogan.

## Make evidence visible

Distinguish current capabilities, experiments and planned work. Link a build badge to
its workflow; name what a test actually covers. **In a private or internal
repository,** a GitHub Actions workflow badge is not accessible on an
external site: show authorized readers the private run instead of adding
a misleading public status image. Use the [private-repository guide](private-repositories.md)
to check plan and visibility constraints. Avoid unsupported “production-ready”,
“secure” and “always green” promises. State missing evidence without treating it as failure
or success. Example commands must match the documented revision and environment.

## Add personality without adding friction

Use one memorable visual idea rather than competing banners.
Before adding borrowed icons, screenshots, fonts or photos, check the
[asset provenance workflow](third-party-assets.md); a project-wide license
or an image-search attribution is not automatically permission to reuse them. Keep essential text outside
images, explain complex diagrams, and prefer a static preview before a large animation.
Use badges as compact navigation to evidence, not as a wall of decoration. A technical
mascot or metaphor needs a plain-language explanation for readers unfamiliar with it.

Before accepting a visual change, inspect the rendered page at a narrow width and in both
themes. Check heading order and descriptive link text; test keyboard and assistive-technology
flows where available. A source-code inspection alone is not a completed visual or
accessibility audit.

## Verify the front page and its source size before splitting a long README

GitHub's [README documentation](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes)
(reviewed 2026-12-19 UTC) describes two independent front-page constraints:
a README in `.github` takes precedence over one at the root, followed by
`docs`, and GitHub truncates displayed README content beyond **500 KiB**.
Do not assume the root file is the one visitors see or that a successful
Markdown link check proves the entire front page is visible.

From a trusted Git checkout, inspect the committed files, not a possibly
modified working tree. For conventional `README.md` names:

```sh
git ls-tree HEAD -- .github/README.md README.md docs/README.md
git cat-file -s HEAD:README.md
```

The first command lists tracked candidates at the selected revision. If the
front page comes from another location, substitute that path in the second
command (for example, `HEAD:.github/README.md`). Inspect other README filename
variants separately; this is not an exhaustive GitHub selection emulator.
A missing object produces a Git error, not a zero-byte result.

The second command prints the uncompressed Git object size in bytes.
**500 KiB = 512,000 bytes**, not 500,000 characters. In a disposable synthetic
Git repository, a root README containing 256,001 copies of UTF-8 `é` had a
committed size of 512,002 bytes; the separate `.github/README.md` had 18 bytes.
Both were visible in the tree inventory. These observed local measurements
do not establish how either README actually renders on GitHub.

If the displayed entry point is too long:

1. Keep the promise, first-success command and expected result, essential
   limitations and contribution route near the start.
2. Move reference material to task-named pages, link to them from the front
   page and update their relative image, file and heading destinations.
3. Recheck the selected file's committed byte count and local links; open
   the actual repository front page at the intended revision and confirm the
   reader routes remain visible and usable.

BeautifulRepo's [offline audit](repository-audit.md) independently refuses to
parse a selected document above its 500 KiB read bound
(`document.too_large`). That finding means the local inspection is limited;
it does not report where GitHub truncates a page. An in-budget document is
not necessarily a good README, and reducing its size is not a usability test.

## A review question

Can someone who has never met the author identify the purpose, find the first useful
result and locate the contribution path without guessing? Record where that journey
breaks; do not replace the observation with a subjective score.

## Sources and examples

Basis: [Starting an Open Source Project](https://opensource.guide/starting-a-project/)
and [Accessibility Best Practices](https://opensource.guide/accessibility-best-practices-for-your-project/).
See our [pattern studies](../case-studies/first-patterns.md) for concrete applications.
