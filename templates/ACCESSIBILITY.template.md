# Accessibility statement scaffold

> **Drafting template — not an accessibility assessment or a live reporting policy.**
>
> Replace every uppercase placeholder with project-specific evidence or an explicit
> limitation. Remove this notice and drafting instructions only after review.

## Scope and priorities

PROJECT_SURFACES_AND_VERSIONS_COVERED

Describe which documentation, interfaces, examples or tools are in scope.
Explain what you aim to make accessible and distinguish third-party interfaces
from surfaces your project controls.

## Verified behavior and known barriers

LAST_REVIEW_DATE_AND_EXACT_REVISION

Record each observation separately. For example, use the following evidence
fields for a particular reader task, rather than a blanket compliance badge.

- Task and page/version: TASK_AND_LOCATION
- Environment (browser, OS, assistive technology or terminal): ENVIRONMENT_OR_NOT_RUN
- Method and actual result: OBSERVATION_OR_NOT_RUN
- Known barrier and available workaround: BARRIER_AND_WORKAROUND_OR_UNKNOWN

List additional environments or tasks that were not tested. If no assessment
has been performed, say so. Passing automated source checks is not evidence
that a screen reader, keyboard or actual browser zoom worked. Do not claim
WCAG conformance without appropriate evidence for the stated scope.

## Report a barrier

VERIFIED_REPORTING_ROUTE_AND_WHO_MONITORS_IT

Invite a text-only report describing the affected page or task, what prevented
completion, the expected behavior and any useful workaround. Environment and
assistive-technology details can be optional; screenshots must not be required.
Do not request medical information, credentials, private logs or other sensitive
data in public. Direct security reports to the project's verified security route
rather than inventing a confidential accessibility inbox.

State only the response expectations that the maintainers can actually support.

## Maintenance

RESPONSIBLE_ROLE_AND_REVIEW_TRIGGERS

Revisit the statement when supported environments, known barriers, evidence or
reporting routes change. State when the evidence was last checked.

---

Drafting notes (remove from the adapted page):

- Choose the intended location and check for competing or inherited statements.
  GitHub documents lookup in `.github/`, the root, then `docs/`. A root file
  can be hidden by a higher-priority file. A source check is not a hosted UI test.
- From the intended reader's account, check the rendered Accessibility tab or
  About link and reporting destination without submitting a test issue. Keep
  unobserved checks marked NOT RUN.
- See [GitHub's accessibility-page guidance](https://docs.github.com/en/communities/setting-up-your-project-for-healthy-contributions/adding-an-accessibility-page-to-your-repository)
  (reviewed 2026-12-16). Adapt the [visual acceptance checklist](../checklists/visual-accessibility-acceptance.md)
  for documentation observations; that checklist is not a conformance certificate.
