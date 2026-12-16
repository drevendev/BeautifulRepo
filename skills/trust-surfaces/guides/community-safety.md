# Community safety files that actually work

A `SECURITY.md` or `CODE_OF_CONDUCT.md` is not a trust badge. It is an operational
promise: somebody must be able to receive a report, protect sensitive details, make a
decision and follow the process the repository publishes.

This guide is for maintainers deciding whether those files are ready to ship. It does not
replace legal, incident-response or platform-specific advice.

## Security reporting: publish the route you can really operate

GitHub recognizes a repository security policy and recommends that it explain supported
versions and how to report vulnerabilities. Keep three GitHub mechanisms distinct:

- `SECURITY.md` publishes reporting instructions. It does **not** enable a private inbox.
- **Private vulnerability reporting** is a separate repository setting. When an owner or
  administrator enables it for a public repository, anyone can use GitHub's private
  `Report a vulnerability` flow; an existing security policy is shown above that form.
- **Repository security advisories** are the maintainer-side private workspace for
  discussing, fixing and eventually disclosing a vulnerability. Authorized maintainers can
  create a draft advisory even when private vulnerability reporting is not enabled.

**In a private or internal repository:** GitHub.com private vulnerability reporting
and repository security advisories are currently **public-repository features**.
Do not instruct colleagues to look for those controls in a private repository.
Use an organization-approved, verified private intake process instead; never
invent a mailbox. See the [plan-aware private repository guide](private-repositories.md).

Do not advertise "security advisories" by themselves as a reporter-facing private route.
Verify the actual entry point a reporter can use before publishing it in a policy.

For GitHub Private Vulnerability Reporting, verify the **intake side** as well as the
reporter-facing form. GitHub documents notification behavior separately: repository
administrators and security managers are notified only when their repository/security-alert
notification settings allow it, and email delivery additionally depends on account
notification preferences. A route is not operational merely because the button exists.
Name who owns triage and make sure that person either receives the expected alerts or has an
explicit routine for checking the repository's security-advisory queue.

A useful security policy answers:

- Which versions or branches receive security fixes?
- Where should a reporter send sensitive details?
- What information is useful in the first report?
- What should *not* be posted in a public issue?
- What acknowledgement or disclosure process can the maintainers genuinely support?

Do not invent an email address, response-time SLA or "private channel" just to complete a
community checklist. Test the chosen route with the same permissions a reporter would use.
If the route cannot be verified, say that the policy is not ready rather than publishing a
placeholder that directs sensitive material nowhere.

Use [the reusable security-policy scaffold](../templates/SECURITY.template.md) as a drafting
aid. It deliberately refuses to supply a fictional contact method.

## Code of conduct: enforcement is part of adoption

GitHub's code-of-conduct guidance explicitly asks maintainers to choose a policy that fits
their community and to consider whether they are willing and able to enforce it. If you
adopt text written by another project or organization, follow its attribution requirements.

Before publishing a code of conduct, decide:

1. **Scope:** where the policy applies.
2. **Expected and unacceptable behavior:** specific enough to guide decisions.
3. **Reporting:** a real route for sensitive conduct reports.
4. **Enforcement:** who can act, what actions are possible and how conflicts are handled.
5. **Attribution and versioning:** where the adopted text came from and which version you use.

Copying a popular code without an enforcement owner is weaker than an honest statement that
the project is still establishing its process.

## Keep sensitive reports out of public issue templates

Open Source Guides recommends public, searchable communication for ordinary project work,
while calling out security issues and sensitive code-of-conduct violations as exceptions
that need a private route. GitHub's coordinated-disclosure guidance likewise warns that,
without a security policy, reporters may fall back to public issues or ad-hoc contact.

That leads to a practical split:

- bugs, feature requests and documentation problems → public issue or discussion;
- vulnerability details, secrets and sensitive abuse reports → verified private route;
- sanitized follow-up and public disclosure → only after the sensitive phase is complete.

Never ask a reporter to paste a secret or exploit into a public issue "for reproducibility."

## Verify inherited community files before claiming a missing policy

A clean clone and the GitHub contribution interface can tell different stories.
GitHub can display policies from an account's public `.github` repository when
a target repository lacks the corresponding local file. Those inherited files
are not part of the target's Git tree or its downloaded source archive.

For each policy under review:

1. Inspect the target's default branch. For supported files with multiple
   valid locations, check `.github/`, the root, and `docs/` in that priority
   order. Record the selected path and commit, not just a filename.
2. If no local file applies, inspect the account's public `.github` repository
   (if it exists) using the same location precedence. Record its revision
   separately. Do not equate an inaccessible source with an absent policy.
3. With the intended contributor permissions, inspect the rendered policy
   or issue chooser without submitting a report. Confirm the effective text
   and visible route; do not infer that a notification was delivered.
4. Record local, inherited, absent or unverified separately. Recheck after
   changes to either repository. A license must remain in the individual
   repository; it cannot be inherited as a default community file.

**Fictional example:** a project inherits an account-wide bug form and security
policy. Its maintainer adds only a local `.github/ISSUE_TEMPLATE/config.yml`
with valid configuration. GitHub then stops using the default issue-template
directory, rather than merging its forms with the local configuration. The
security policy can still be inherited independently. Verify the chooser before
telling users to select the old bug form, and verify security intake separately.

The public defaults can also apply to private repositories, so never put
private contacts or internal instructions in that public defaults repository.
An offline audit cannot establish inheritance or the live contribution route;
report those as unverified unless independently inspected.

Source: [GitHub default community health files](https://docs.github.com/en/communities/setting-up-your-project-for-healthy-contributions/creating-a-default-community-health-file),
reviewed **2026-12-06 UTC**. The example is illustrative, not an observed
GitHub configuration or a tested report submission.

## Accessibility statements: describe evidence and the reporting route

A repository accessibility statement is a practical reader-facing explanation, not
an accessibility certificate. State which surfaces are covered, what was tested,
known barriers and how a reader can report one in text. Keep untested environments
explicit; do not make a screenshot or a medical disclosure a condition of reporting.

Use the [editable accessibility statement scaffold](https://github.com/drevendev/BeautifulRepo/blob/master/templates/ACCESSIBILITY.template.md)
and compare [BeautifulRepo's own statement](https://github.com/drevendev/BeautifulRepo/blob/master/ACCESSIBILITY.md). GitHub documents
Accessibility tab and About-section discovery, with `.github/`, root and `docs/`
lookup priority. Check the actual default-branch file and the hosted discovery route
separately. Do not submit a test issue just to verify that the form is reachable.
Source: [GitHub accessibility-page guidance](https://docs.github.com/en/communities/setting-up-your-project-for-healthy-contributions/adding-an-accessibility-page-to-your-repository),
reviewed **2026-12-16**. This describes the documented mechanism, not a hosted
observation for BeautifulRepo.

## Readiness review

Before marking either policy as complete, verify all of these:

- [ ] The reporting destination exists and the intended maintainer can access it.
- [ ] A reporter can discover the route without already knowing a maintainer personally.
- [ ] The maintainer responsible for intake receives the expected alerts or explicitly checks the private-report queue.
- [ ] Public issue templates warn against posting secrets or sensitive exploit details.
- [ ] The policy does not promise response times, confidentiality or staffing that are unproven.
- [ ] The maintainer knows who makes enforcement or disclosure decisions.
- [ ] Third-party policy text, if any, is used under its actual license/attribution terms.
- [ ] The route is rechecked when repository ownership, permissions or platform settings change.

File presence can satisfy a platform checklist while still failing every item above. Treat
the checklist as discovery, then inspect whether the process works.

## BeautifulRepo's current decision

**Security (updated 2026-10-22).** The owner enabled GitHub private vulnerability
reporting for this repository and published [`SECURITY.md`](https://github.com/drevendev/BeautifulRepo/blob/master/SECURITY.md). It names the
maintainer who triages, the reporter-facing form, what counts as a vulnerability for these
tools, and supported versions. It promises no response time, because one maintainer cannot
guarantee one. The intake side still depends on the maintainer's GitHub notification
settings, as described above.

**Conduct (decided 2026-10-23: not applicable for now).** BeautifulRepo does not publish a
`CODE_OF_CONDUCT.md`. A conduct policy needs two things this one-maintainer project does
not have: a private channel for conduct reports that someone checks, and an enforcement
path that doesn't rest on the person a report might concern. The owner decided not to
create a placeholder in the meantime. `CONTRIBUTING.md` tells readers not to post private
material and points sensitive abuse to GitHub's platform reporting facilities, without
pretending that this repository operates a confidential inbox. On BeautifulRepo's own
repository checklist, the conduct item is therefore "not applicable, with this reason",
not a pass. Reconsider when a second maintainer joins or a verified private channel
exists ([decision record 0006](https://github.com/drevendev/BeautifulRepo/blob/master/docs/decisions/0006-no-unverified-channels.md)). The
reusable security scaffold in `templates/` remains a template for other projects.

## Sources and limits

Reviewed **2026-10-07**:

- [GitHub: About community profiles for public repositories](https://docs.github.com/en/communities/setting-up-your-project-for-healthy-contributions/about-community-profiles-for-public-repositories) — file recognition and community-profile behavior.
- [GitHub: Creating a default community health file](https://docs.github.com/en/communities/setting-up-your-project-for-healthy-contributions/creating-a-default-community-health-file) — recognized `.github` / root / `docs` precedence and account-level defaults.
- [GitHub: Adding a security policy to your repository](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/configure-vulnerability-reporting/add-security-policy) — supported versions and vulnerability-reporting instructions.
- [GitHub: Privately reporting a security vulnerability](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/report-privately) — private vulnerability reporting is separate from `SECURITY.md` and only works when enabled.
- [GitHub: Configuring private vulnerability reporting](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/configure-vulnerability-reporting/configure-for-a-repository) — intake ownership and maintainer notification behavior.
- [GitHub: Creating a repository security advisory](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/fix-reported-vulnerabilities/create-repository-advisory) — maintainer-created draft advisories and their permissions.
- [GitHub: Coordinated disclosure of security vulnerabilities](https://docs.github.com/en/code-security/concepts/vulnerability-reporting-and-management/coordinated-disclosure) — disclosure context and the risk of public fallback when no reporting route is documented.
- [GitHub: Adding a code of conduct to your project](https://docs.github.com/en/communities/setting-up-your-project-for-healthy-contributions/adding-a-code-of-conduct-to-your-project) — adoption, enforcement readiness and attribution.
- [Open Source Guides: Security Best Practices for your Project](https://opensource.guide/security-best-practices-for-your-project/) — current security-policy, private-reporting, triage and lightweight incident-response guidance.
- [Open Source Guides: Building Welcoming Communities](https://opensource.guide/building-community/) — public communication with explicit security/conduct exceptions.

This is bounded source review, not complete coverage of GitHub security features, incident
response, employment law, moderation law or the full Open Source Guides corpus.
