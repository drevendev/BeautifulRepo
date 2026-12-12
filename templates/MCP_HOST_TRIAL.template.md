# Local MCP host trial — editable evidence record

**Blank record, not a result or release claim.** Copy once per host, platform
and server source revision. Use disposable synthetic repositories and an
authorized host session. Keep raw receipts private; share only reviewed
synthetic excerpts. See the [local MCP guide](../guides/local-mcp.md) and
[confidentiality checklist](../checklists/confidentiality.md).

## 1. Identify the experiment

- Observation date/time (UTC):
- Actual host and version, OS/architecture:
- Instructions permalink and revision:
- Installed server source SHA (observed detached checkout):
- Python executable/version and installed MCP SDK version:
- Installation/setup command results and private evidence reference:
- Configured absolute interpreter, server and fixture root (private record only):
- Registration scope, pre-existing name check and observed connection status:
- Stdio transport and negotiated protocol version (or not exposed):
- Host session/data-use authorization and synthetic-only scope:

## 2. Establish independent expected results

Prepare a healthy and a deliberately broken synthetic fixture. Record their
initial file inventory/digests, the exact checker arguments and independent
direct-checker receipts from the **same server source**. Note any setup or
checker failure before testing the host. A newer development checkout's
offline preview options may not exist at an older installation pin; use
the direct checker commands available at the installed revision rather than
silently switching sources.

- Healthy fixture identity and intended result:
- Broken fixture identity, deliberate defect and intended result:
- Direct receipts, exit codes and baseline coverage:
- Actual host discovery evidence (observed tool names, not a config listing):

## 3. Record observed calls

Fill each row with the observed exit code/state, a private reference to the
actual structured response, the corresponding direct result, and whether
they agree. A host's prose summary alone is not a structured tool receipt.
Use `NOT RUN` or `NOT EXPOSED` where appropriate.

| Fixture | Tool | Direct result | Host result / evidence | Agreement |
| --- | --- | --- | --- | --- |
| Healthy | audit_repository | | | |
| Healthy | check_documentation_links | | | |
| Healthy | check_html_navigation | | | |
| Broken | audit_repository | | | |
| Broken | check_documentation_links | | | |
| Broken | check_html_navigation | | | |

Record the finding or diagnostic that the broken fixture actually produces,
not just a count. An audit exit 0 does not imply a healthy repository. If the
selected revision supports the guide's saved-receipt comparison, retain its
result too. Matching incomplete receipts are not completed checks.

- Actual user prompt and observed host tool-call evidence:
- Negative/scope or missing-root scenarios attempted, results and limits:
- Unexpected diagnostics, pending approval, missing tool or mismatch:
- Final fixture inventory/digests compared with initial inventory:
- Other filesystem/host behavior not observed (e.g. transient writes):

## 4. Close the trial

- Host closed and server child stopped:
- Only this trial's registration removed; observed confirmation:
- Disposable environment cleanup outcome:
- Remaining limitations and next reproducible step:

**Verdict for this specific host/source/platform: NOT RUN** — replace with
one of PASS, FAIL or INCONCLUSIVE after attempting the trial. A PASS requires
observed setup, discovery, all six intended checker-consistent calls on
complete synthetic evidence and unchanged final fixture files. Record an
observed failure as FAIL. Missing or inaccessible required evidence is
INCONCLUSIVE, not PASS; an unexposed protocol version alone does not establish
a mismatch. Record cleanup and any unexpected change separately. Even PASS
does not certify continuous read-only behavior, model quality, another
platform, the other host or release readiness.

Before publishing, redact absolute paths, credentials, private contents and
host configuration; never publish an unreviewed full transcript.
