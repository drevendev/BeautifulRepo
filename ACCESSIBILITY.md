# Accessibility

BeautifulRepo aims to make repository documentation understandable and usable
without requiring a particular visual presentation, input device or paid service.
This page covers our own handbook, examples and offline tools, not the
accessibility of every repository that uses them.

## What we design for

- Keep essential instructions and results as selectable text, with meaningful
  headings, descriptive links and text equivalents for informative media.
- Prefer readable layouts in light and dark themes and at narrow widths.
- Keep runnable starter instructions explicit about prerequisites and expected
  output. Do not require screenshots to understand a command's result.
- Treat keyboard access, visible focus, contrast and assistive-technology
  behavior as separate verification tasks.

## Evidence and limitations

Our [visual README guide](guides/readme-visuals.md) explains the design
principles and our [visual acceptance checklist](checklists/visual-accessibility-acceptance.md)
provides a repeatable manual review, including keyboard, zoom, theme and
screen-reader observations.

The offline checks can identify some broken destinations, missing image
attributes and other structural problems. The contrast calculator evaluates
declared text/background color pairs, not actual browser rendering. See
[tool documentation](tools/README.md) for individual scope and limits.

There is no complete accessibility conformance assessment or supported
assistive-technology matrix for BeautifulRepo. In particular, a passing source
check does not establish that GitHub-rendered diagrams, screenshots or navigation
work with a screen reader. The examples have different verification scopes;
consult each example's documented evidence before relying on it. GitHub's
interface itself is outside our control.

## Report a barrier

Use the repository's [issue forms](https://github.com/drevendev/BeautifulRepo/issues/new/choose)
and choose **Bug, broken guidance or accessibility barrier**. If the barrier
prevents you from reproducing a step, describe what you attempted instead.
Use the [Discussions page](https://github.com/drevendev/BeautifulRepo/discussions)
for questions. A useful report can be entirely text based. Include, if known:

- the page or example and the task you were trying to complete;
- what prevented you from completing it, and what you expected instead;
- the revision or URL, browser/OS or terminal, and relevant settings or
  assistive-technology version, if you are comfortable sharing them;
- any workaround that helped.

Do not include medical information, private repository content, credentials
or unsanitized logs. Screenshots are optional. For a security vulnerability,
use the route in [SECURITY.md](SECURITY.md) rather than a public report.

## Maintaining this page

Contributors can propose corrections and accessibility improvements through
the [contribution workflow](CONTRIBUTING.md). Use the visual acceptance checklist
when changing reader-facing media or layout, record what actually ran, and
identify untested cases. Update this page when reporting routes or the scope
of verified accessibility evidence changes. No response deadline or
conformance claim is implied.

Source for the repository accessibility-page convention:
[GitHub Docs — Adding an accessibility page to your repository](https://docs.github.com/en/communities/setting-up-your-project-for-healthy-contributions/adding-an-accessibility-page-to-your-repository)
(reviewed 2026-12-16). Actual hosted placement must be checked separately after
integration; a source file alone is not a hosted UI observation.
