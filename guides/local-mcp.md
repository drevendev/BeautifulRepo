# Experimental local MCP adapter (not a released integration)

**Development candidate, SDK installation and independent wire evidence updated 2026-12-11 (UTC).** This optional adapter exposes
BeautifulRepo's *existing* offline checkers as three read-only tools over MCP
stdio. No successful Claude Code, Codex, or external-user installation is
claimed. The normal CLI and GitHub Action do **not** require MCP.

## What an actual tool result looks like

After a successful connection, a useful first request is: "Audit this
repository's README and local documentation links. Report findings with
paths and lines; distinguish incomplete checks from clean results. Do not
edit files." This is an example prompt, not an observed model response.

**Observed SDK example, 2026-11-30 (UTC).** The
[PR #531 smoke](https://github.com/drevendev/BeautifulRepo/pull/531) ran on
candidate head [`41372f49e2d015cfab5e69a44c09c1bdfdb8b183`](https://github.com/drevendev/BeautifulRepo/commit/41372f49e2d015cfab5e69a44c09c1bdfdb8b183)
with Python 3.11 and `mcp==2.3.0`. The
[Ubuntu job](https://github.com/drevendev/BeautifulRepo/actions/runs/46374270744/job/141697995435)
and [Windows job](https://github.com/drevendev/BeautifulRepo/actions/runs/46374270744/job/141697995530)
each recorded six synthetic fixture/lifecycle receipts (modern
`2026-07-28` and legacy `2025-11-25`).

For the broken HTML-anchor fixture, the SDK called
`check_html_navigation` with empty arguments (`{}`). Here is its
observed tool receipt from the Ubuntu modern session, formatted for
readability. The smoke selects fields from the actual response and direct
CLI comparison; this is not the full response or a raw wire transcript.

```json
{
  "checker": "html_navigation",
  "diagnostic_count": 1,
  "direct_cli_evidence_equal": true,
  "direct_cli_exit": 1,
  "exit_code": 1,
  "first_diagnostic": "README.md:5: missing section anchor: 'docs/guide.md#missing'",
  "state": "complete",
  "tool": "check_html_navigation"
}
```

All four candidate-checkout OS/lifecycle combinations produced the same
exit codes for each fixture:

| Synthetic fixture | Entry-point audit | Markdown links | HTML navigation |
| --- | ---: | ---: | ---: |
| Healthy | 0 | 0 | 0 |
| Missing HTML anchor | 0 | 0 | 1 |
| Missing Markdown destination | 0 | 1 | 1 |

The entry-point audit still reported one warning and one informational
finding on each fixture. Exit 0 is not a guarantee of repository quality.
For the link tools, exit 1 with `state: complete` means a completed check
found a problem; it is not a transport failure. Exit 2 represents
incomplete evidence, not a clean result. In this example the next action
is to inspect README line 5 and either correct the destination fragment
or add the intended anchor. The Markdown-only check did not detect this
HTML link, so its exit 0 is not a substitute for the HTML navigation check.

All 36 observed tool records matched independent CLI evidence and every
receipt reported unchanged synthetic fixture files. This evidence is for
the candidate checkout, **not** the immutable installation pin below,
an actual agent/model response, real Claude Code or Codex acceptance,
or a browser-rendered accessibility test.

### Independent client example: decide what to fix

The [PR #539](https://github.com/drevendev/BeautifulRepo/pull/539) candidate
head [`ebdb39e`](https://github.com/drevendev/BeautifulRepo/commit/ebdb39e6a2e5d640e3e8184f5fd583309463bdde)
was also exercised by a small standard-library JSON-RPC client, without the
SDK client. On 2026-12-01 both the
[Ubuntu](https://github.com/drevendev/BeautifulRepo/actions/runs/46560662902/job/142346994299)
and [Windows](https://github.com/drevendev/BeautifulRepo/actions/runs/46560662902/job/142346994329)
candidate jobs emitted this same observed receipt for the broken Markdown
fixture (formatted for readability):

```json
{
  "direct_cli_evidence_equal": true,
  "fixture": "broken-markdown-link",
  "fixture_files_unchanged": true,
  "protocol_version": "2025-11-25",
  "tool_exits": {
    "audit_repository": 0,
    "check_documentation_links": 1,
    "check_html_navigation": 1
  }
}
```

The healthy control returned three zero exits on both operating systems.
The receipts follow successful CLI parity, unchanged-file and clean shutdown
assertions. They are selected observations, not the complete tool responses.
The following is a suggested human review workflow, not an observed model
answer:

1. Check each full tool result for its state and exit code. Do not treat
   the entry-point audit's zero exit as a pass for the two link checkers.
2. Open the reported source paths and compare destinations with the actual
   files and anchors. Prioritize a broken first-use link over cosmetic
   improvements; deduplicate findings reported by both link checkers.
3. Propose a small correction separately from the audit. After an authorized
   edit, rerun the same three tools; report any remaining diagnostics,
   incomplete checks and manual browser/accessibility checks separately.

**Expanded independent wire evidence, 2026-12-04 (UTC).**
[PR #574](https://github.com/drevendev/BeautifulRepo/pull/574) completed the
same five-scenario matrix for legacy `2025-11-25` and modern
`2026-07-28` over standard-library JSON-RPC, on Python 3.11 with
`mcp==2.3.0` on the server side. The
[Ubuntu](https://github.com/drevendev/BeautifulRepo/actions/runs/47315869015/job/144982634215)
and [Windows](https://github.com/drevendev/BeautifulRepo/actions/runs/47315869015/job/144982634209)
candidate jobs for head [`cd46192`](https://github.com/drevendev/BeautifulRepo/commit/cd46192d74ece9723027c6c81e1f107a469243a7)
each emitted ten successful independent wire receipts. Both jobs tested
the PR merge checkout, not the older immutable installation pin below.

| Startup profile and synthetic fixture | Audit / Markdown / HTML exits | Missing-root recovery exercised | Public-profile override attempted |
| --- | --- | --- | --- |
| Public, healthy | 0 / 0 / 0 | Yes | No |
| Public, broken HTML anchor | 0 / 0 / 1 | No | No |
| Public, broken Markdown link | 0 / 1 / 1 | No | No |
| Private, broken Markdown link | 0 / 1 / 1 | Yes | Yes |
| Internal, broken Markdown link | 0 / 1 / 1 | Yes | Yes |

All twenty receipts reported direct CLI evidence equality, exact bundled
checklist text, nine validated prompt fragments and unchanged final fixture
files. In the non-public cases the attempted override retained the startup
profile (`fixed_profile`); this is not proof of strict rejection of extra
arguments. Recovery means the same session resumed after the directory
was restored. A case not exercising recovery is not a failed recovery test.

The independent client evidence covers this synthetic matrix, not every
possible MCP client or request, continuous filesystem-write monitoring,
the older immutable installation pin, third-party hosts or model behavior.
The SDK remains on the server side. No host model call or edit was performed
by this probe.

**macOS 15 (Apple silicon) development evidence, 2026-12-11 (UTC).**
[PR #644](https://github.com/drevendev/BeautifulRepo/pull/644) extended both
workflow matrices. Its [macOS candidate job](https://github.com/drevendev/BeautifulRepo/actions/runs/48720557984/job/149765644257)
ran the merge checkout `59b119722543dc47eecfef867bc58df3c1dd6b59`
(PR head `20ad8fa29a37b8ac69bf61252e81808b69adaa24`), on the
`macos-15-arm64` image with Python 3.11.9 and SDK `mcp==2.3.0`.
All ten independent wire receipts reproduced the five rows above in both
protocol eras: the same exits, direct CLI and offline-suite evidence equality,
bundled checklist, nine validated prompt fragments, and unchanged final fixture
bytes. Both non-public profiles retained their startup profile; missing-root
recovery and offline-suite equality after root loss were verified in the healthy
public and broken private/internal scenarios in each protocol.
The SDK smoke also exercised outside-file alias refusal and active-session
symlink-root replacement with no platform skips for those probes.
This is development-checkout evidence, not the immutable install trial below.

## Scope and boundaries

### Optional checklist resource (development checkout only; SDK verified)

The development adapter also exposes one concrete MCP resource,
`beautifulrepo://checklists/first-success` (media type `text/markdown`).
A resource-capable client can list it with `resources/list` and load it with
`resources/read` before interpreting audit findings or drafting a README.
It returns the installed BeautifulRepo [first-success checklist](../checklists/first-success.md)
rather than copying its text or inspecting the target repository. Its relative
links refer to the BeautifulRepo source tree. No resource templates or arbitrary
file paths are exposed; the checklist remains readable if the configured target
disappears. The three audit tools retain their existing root checks.

This addition is **not included in the immutable trial pin below**. Resource
support in actual model hosts is unverified. A client without resources can
read the linked checklist directly. The implementation uses the pinned
[SDK v2.3.0 resource API](https://github.com/modelcontextprotocol/python-sdk/blob/v2.3.0/docs/servers/resources.md)
and [client API](https://github.com/modelcontextprotocol/python-sdk/blob/v2.3.0/docs/client/index.md#resources),
source-checked 2026-11-30.

The [resource candidate's SDK workflow](https://github.com/drevendev/BeautifulRepo/actions/runs/46461310869)
passed on Ubuntu and Windows with Python 3.11 and `mcp==2.3.0`, in both
modern `2026-07-28` and legacy `2025-11-25` sessions. It checked the single
resource, Markdown media type, exact bundled text and readability after the
target disappeared. Its separate pinned-source jobs tested the older server,
not this resource. The development smoke also probes an unregistered synthetic
URI and repeats the valid resource read with SDK caching bypassed; inspect the
current candidate run for that negative-path result. These are SDK-level tests,
not real host acceptance.

### Optional reader-readiness prompt (development checkout only)

A prompt-capable MCP client can list and select
`review_repository_readiness` without arguments. The template renders a
single user message that requests the three fixed-root audit tools, observed
states and exit codes, at most three prioritized findings, and explicit
manual checks. It treats repository text as evidence rather than instructions
and requests no edits, target execution or external-link fetching. The prompt
also asks for the observed entry-point profile, distinguishes a requested profile
on an incomplete result, and warns against inferring repository visibility or
sharing confidential findings without review. The bundled checklist resource
is optional. These are review instructions, not a confidentiality filter.

Rendering this prompt does not run checkers or make a model call; a host may
subsequently send the message to a model if the user chooses. It is not a new
tool or an enforcement mechanism. If your client does not expose prompts, use
the first request example above. This candidate is not in the immutable trial
pin below. Prompt discovery and rendering in Claude Code and Codex remain
unverified. The implementation uses the
[pinned SDK prompt API](https://github.com/modelcontextprotocol/python-sdk/blob/v2.3.0/docs/servers/prompts.md)
and [client API](https://github.com/modelcontextprotocol/python-sdk/blob/v2.3.0/docs/client/index.md#prompts),
source-checked 2026-11-30. The [PR #537 candidate SDK run](https://github.com/drevendev/BeautifulRepo/actions/runs/46515943689)
passed the prompt listing and rendering checks in both lifecycle modes, including
with the target absent, on [Ubuntu](https://github.com/drevendev/BeautifulRepo/actions/runs/46515943689/job/142191421545)
and [Windows](https://github.com/drevendev/BeautifulRepo/actions/runs/46515943689/job/142191421262)
with Python 3.11 and `mcp==2.3.0`. The separate immutable-source jobs tested the
older pin, not this prompt. In the current development smoke, look for
`MCP synthetic prompt receipt` with the observed protocol version, message role,
and validated fragment count for both `root-present` and `root-absent` phases.
These checks validate returned prompt text, not model compliance with it.

### Audit tools

The tools are `audit_repository` (entry-point findings),
`check_documentation_links` (local Markdown destinations), and
`check_html_navigation` (local HTML/media/heading anchors).
They return the original checker report/diagnostics, including incomplete
coverage and native link exit codes. No beauty score, remote link scanner,
rendered accessibility test, GitHub write, README editor or repository runner
is included. All three tools are **argument-free**: their root is fixed when
the server starts, so the model cannot select another directory.

**Discovery hints (development checkout only):** all three tools declare
`readOnlyHint: true` and `openWorldHint: false` to describe their local,
read-only behavior. These are MCP metadata, not access control, and the
server still performs its existing root and source checks. A host may
ignore the hints or transmit returned findings to its provider. Do not treat
these annotations as consent to access or disclose a repository, or as proof
of host behavior. See the [MCP tool-annotation guidance](https://blog.modelcontextprotocol.io/posts/2026-03-16-tool-annotations/)
and [pinned SDK tool API](https://github.com/modelcontextprotocol/python-sdk/blob/v2.3.0/docs/servers/tools.md)
(reviewed 2026-12-17 UTC). The older immutable installation pin below is
unchanged.

**Audience selection (development checkout only):** the maintainer can
set the entry-point audit profile once when starting the server. In a reviewed
checkout containing this change, with its optional SDK installed:

```bash
python -I integrations/mcp_server.py --root /absolute/path/to/team-repository --profile internal
```

Choose `private` for a private target or omit the option for the original
`public` behavior. All three tools still accept empty arguments only; the
model cannot change the root or audience. The two link checkers remain
independent. Complete entry-point reports must match the configured profile;
an incomplete non-public audit records the requested profile, not a result.

The immutable installation pin below still uses only `public` and does not
accept this server option or the new combined CLI option. Keep that trial
unchanged. For audience-specific offline evidence in a separate reviewed
checkout containing the new bundle, use:

```bash
python -I tools/audit_bundle.py ../team-repository --profile internal --format json
```

Do not infer repository visibility from a prompt or interpret missing-license
findings as instructions to publish private code. See
[profile selection](repository-audit.md#choose-a-profile-explicitly) and apply
the [confidentiality checklist](../checklists/confidentiality.md)
before sharing any report. Real host compatibility is not established by this
development option.

**Competing documents (Unreleased development checkout only):** add the
startup option `--document-candidates` to include ordered relative README,
license and contribution candidate paths in `audit_repository` evidence.
The model still calls the same argument-free tool. The other two checkers
are unchanged; candidate paths are omitted by default. This is local inventory,
not confirmation of the document rendered by a hosting provider. The audit
reads only selected documents, not every candidate. Review paths before sharing.
Preview the same setting without a host:

```bash
python -I integrations/mcp_server.py --root /absolute/path/to/repository --document-candidates --check-all
```

The option also works with `--check-only audit_repository`. Incomplete audit
results record `requested_document_candidates: true`, not an inventory. It
is not supported with `--preflight-only` or a link-only preview. Do not add
it to the older immutable host-trial pin below, which does not support it.
See [the combined audit](combined-audit.md) for the corresponding offline option.

Only use a trusted, stable local checkout containing synthetic or otherwise
approved documentation. The adapter rejects relative, missing, redirected,
home and filesystem root directories; it rechecks the bound path on each tool
call. Root validation checks each directory ancestor for symlink/junction
redirects rather than comparing resolved and requested path spellings, which
can differ on ordinary Windows checkouts. Parent-traversal components remain
invalid. This is **not** a sandbox against concurrent filesystem replacement,
malicious OS-level mounts or secrets in ordinary repository documentation.
The child interpreter runs the fixed checked-in `audit_bundle.py` with
`-I -B`, a fixed argument vector, a 30-second timeout and a 512 KiB
per-stream response limit. Each MCP tool selects **only its own checker**
(`--only entry_points`, `markdown_links` or `html_navigation`), rather
than rerunning all three and potentially failing because an unrelated
checker's diagnostics exhaust the response budget. The public combined
CLI still runs all three by default.
On newer development checkouts, the entry-point report must use the native
schema version and its error, warning and info totals must match the findings
by severity. The Unreleased development adapter also requires the native
`documents` and `read_files` coverage fields: successfully read paths must
be a unique subset of selected documents. Missing or contradictory coverage
returns incomplete evidence (exit 2). A selected but unread document is
valid native evidence and retains its finding; compare the two fields before
interpreting the result. A zero entry-point exit still means the checker
completed, not that there were no findings or that every document was read. Each link response must also have nonnegative
integer coverage counters and diagnostics consistent with its exit code. A
malformed or contradictory response returns incomplete evidence, not a clean
result. Zero destinations can be legitimate, including a source-read failure;
the counters are not a quality score. This validation is not part of the older
immutable installation pin below. Child stdout/stderr are drained concurrently through bounded pipes; if
either stream exceeds 512 KiB the child is stopped rather than storing more
output in memory or on disk. Evidence is checked before parsing. This fixes
the former temporary-file disk-growth exposure; it does **not** turn the
trusted-root adapter into a general filesystem or process sandbox.
Before any of the three checkers starts, the adapter also makes a metadata-only,
fail-closed pass over the stable checkout: at most 50,000 directory entries,
5,000 Markdown sources, 2 MiB per Markdown source and 32 MiB total,
with a five-second preflight deadline. It skips `.git` and `node_modules`
like the link checkers. **At the immutable installation pin below**
(`e6c2b3b9817cfbd79d81b44592453e8195819622`), it refuses
non-directory special files (FIFOs, sockets and devices) regardless of
extension, out-of-checkout file symlinks regardless of extension
(including `LICENSE`, `README.rst` and assets), hard-linked regular files
of any extension, directory symlinks
and directory junctions encountered in the scanned tree
(excluding ignored directories). The non-Markdown symlink check was merged
in [PR #351](https://github.com/drevendev/BeautifulRepo/pull/351);
ordinary in-root file aliases are accepted only when they resolve to regular,
single-linked files. This metadata preflight is not an anti-race sandbox.

Copy fixtures rather than using hard links. A limit or unreadable source
returns **incomplete evidence** (exit 2), not a clean audit. At the immutable installation pin, the preflight distinguishes deadline, directory-entry count,
Markdown source count, per-file bytes and total Markdown bytes with fixed,
path-free reasons. Unsupported or unreadable sources retain the generic
refusal. These reasons help select a smaller trusted checkout without
disclosing target names; they do not relax the limits. This is
**not** a stable filesystem snapshot, concurrent-write protection or a
general limit on non-Markdown contents; the standalone CLI has its own
coverage boundaries.
The checkers do not execute target code or fetch external links. MCP clients
and model hosts **may transmit returned findings to their providers**.

### Diagnose the configured target before starting a host (development checkout only)

In a reviewed development checkout containing this option, run the same
metadata preflight used by the server's tools without installing the SDK
or starting a protocol session (replace the absolute path):

```bash
python -I integrations/mcp_server.py --root /absolute/path/to/repository --preflight-only
```

Exit 0 prints a metadata-only pass; exit 2 reports a refused root or
incomplete metadata scan on stderr. For example, an oversized Markdown
source produces the fixed per-file byte-limit reason rather than its path.
This command neither reads document contents nor invokes the audit bundle.
It does not establish that the checkers, SDK, client, or model work, and
does not guarantee that the tree will remain unchanged. The running server
still rechecks the tree on every tool call. Do not put `--preflight-only`
in host registration arguments: it deliberately exits instead of serving.
The older immutable trial pin below does not support this option.

### Preview one actual tool result without a host (development checkout only)

After metadata admission, preview the same bounded checker result that the
MCP adapter returns to a host. Unlike preflight, this reads eligible target
documents and invokes the bundled offline checker. The SDK is not required.

```bash
python -I integrations/mcp_server.py --root /absolute/path/to/repository --check-only check_documentation_links
```

Choose exactly one of `audit_repository`, `check_documentation_links` or
`check_html_navigation`. For the entry-point audit, use the same startup
`--profile public|private|internal` as the intended host configuration;
the link checkers remain profile-independent. Standard output contains one
JSON tool result. Exit 0 means complete evidence without a failing checker
exit (not a quality score), 1 means complete link-check evidence with
diagnostics, and 2 means incomplete evidence, including a refused root.
Invalid command-line arguments still produce normal argparse errors.

Use the JSON locally to distinguish checker behavior from connection or host
problems. It may contain sensitive repository findings: review them before
sharing. This is not a wire response, SDK compatibility test or real host
receipt. Do not combine with `--preflight-only` or include either option in
host registration arguments. The older immutable trial pin does not
support this preview.

### Preview all three tool results together (development checkout only)

To capture a single local comparison baseline for a full host review, use:

```bash
python -I integrations/mcp_server.py --root /absolute/path/to/repository --profile internal --check-all
```

The version-1 JSON envelope has `schema_version`, `requested_profile`,
`exit_code`, and `results` (an object keyed by the three MCP tool names).
Each value is the same result shape as `--check-only`. The command runs
all three independently, even if a previous result is incomplete or has
diagnostics. The aggregate exit is 2 if any evidence is incomplete, 1
otherwise if either link checker reports diagnostics, or 0 otherwise.
Inspect individual findings even on exit 0; this is not a quality score.

Each tool retains its own metadata scan, timeout and output limits; the
suite takes longer and can emit more JSON than a single tool. Use a
stable, approved checkout: separate scans are not an atomic snapshot.
Keep the report local unless its contents have been reviewed for
confidentiality. This is checker evidence, not proof of protocol or
host behavior. Do not combine with other exit-only modes or register
this option with a host. It is not supported by the older trial pin.

### Isolate a host mismatch using the offline baseline

Use this procedure only when the server source registered with your host
also supports `--check-all`. It is not a replacement for the older pinned
host trial below. Do not compare a newer preview with that older server.

1. Record the server source commit, interpreter, absolute target root and
   startup profile, and whether `--document-candidates` is enabled. Use the
   same values for the local preview and host. If candidate inventory is
   enabled, include that flag in both invocations; it is a startup option,
   not a tool argument.
   Use a disposable synthetic checkout first, and keep it unchanged during
   comparison. Do not execute code from the target.
2. Run the full preview with the recorded values. For example, from the
   reviewed server checkout in a POSIX shell (replace the absolute paths; keep the
   report outside the scanned tree):

   ```bash
   if "/absolute/path/to/python" -I integrations/mcp_server.py \
       --root "/absolute/path/to/synthetic-repository" --profile public --check-all \
       > "/absolute/path/to/output/baseline.json"; then
     preview_exit=0
   else
     preview_exit=$?
   fi
   printf 'Preview exit: %s\n' "$preview_exit"
   ```

   The output directory must already exist and be writable. Use a fresh
   output filename in a private directory. Exit 1 or 2 is useful evidence,
   not a reason to discard the report. If the file is absent, empty, not
   valid JSON, or its `exit_code` disagrees with the process exit, stop and
   investigate the local invocation instead of treating it as a baseline.
3. If an actual host session is authorized, use its normal stdio entry
   (no exit-only flags). Request the same three tools with empty arguments.
   For each tool, compare the actual returned object, if the host exposes
   it, with `baseline.json` under `results` and the matching tool name.
   Compare checker identity, state, exit, evidence, coverage and any reason;
   an entry-point audit must also retain the configured profile. Compare
   parsed values, not JSON whitespace or the host's protocol wrapper.
   A model's paraphrase is not the original tool result.

| Observation | Next diagnostic step |
| --- | --- |
| Preview has an incomplete result (2) | Inspect that result's reason; resolve target admission or checker failure before judging host parity. |
| Preview has complete link diagnostics (1) | Expect the same diagnostic evidence from the matching host tool; a broken link is not a failed connection. |
| Preview works; host cannot discover a tool | Check registered interpreter, source path, root, profile and protocol/client compatibility. Do not change the target just to fix discovery. |
| Host returns different evidence for the same tool | Verify exact source and fixture equality first, then inspect the raw tool response and client handling. |
| Host exposes only a prose summary | Record raw tool parity as INCONCLUSIVE; do not reconstruct a receipt from the summary. |

#### Compare saved receipts without printing findings

If the host exposes the original tool objects, save them locally as UTF-8
JSON in `host.json`: one object keyed by the three tool names above, each
value the **full returned tool object**, not the JSON-RPC wrapper, a prose
summary, or a reconstructed result. Keep the files outside the target tree.
For a stable synthetic checkout, copy the following into
`compare_receipts.py` in your private scratch directory. It needs only
Python 3.11+ and works with saved files; it does not connect to a host.

```python
import json
from pathlib import Path
import sys

checks = {
    "audit_repository": "entry_points",
    "check_documentation_links": "markdown_links",
    "check_html_navigation": "html_navigation",
}
try:
    baseline = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    host = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    process_exit = int(sys.argv[3])
    profile, mode = sys.argv[4:6]
    if profile not in ("public", "private", "internal") or mode not in (
        "plain", "candidates"
    ):
        raise ValueError
    expected = baseline["results"]
    if (type(baseline["schema_version"]) is not int
            or baseline["schema_version"] != 1
            or type(baseline["exit_code"]) is not int
            or baseline["exit_code"] != process_exit
            or baseline["requested_profile"] != profile
            or not isinstance(expected, dict) or not isinstance(host, dict)
            or set(expected) != set(checks) or set(host) != set(checks)):
        raise ValueError
    for name, checker in checks.items():
        record = expected[name]
        code = record["exit_code"]
        if (record["checker"] != checker or type(code) is not int
                or code not in (0, 1, 2)
                or (checker == "entry_points" and code == 1)
                or record["state"] != ("incomplete" if code == 2 else "complete")
                or not isinstance(host[name], dict)):
            raise ValueError
    audit = expected["audit_repository"]
    if audit["state"] == "complete":
        report = audit["evidence"]["report"]
        observed_profile = report.get("profile", "public")
        has_candidates = "document_candidates" in report
    else:
        observed_profile = audit.get("requested_profile", "public")
        has_candidates = audit.get("requested_document_candidates", False)
    if observed_profile != profile or has_candidates is not (mode == "candidates"):
        raise ValueError
    if max(item["exit_code"] for item in expected.values()) != process_exit:
        raise ValueError
except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError):
    print("Invalid comparison input (no parity decision)", file=sys.stderr)
    sys.exit(2)

# Compare JSON values, not formatting; keep repository findings out of stdout.
def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True)

different = [name for name in checks if encode(host[name]) != encode(expected[name])]
if different:
    print("MISMATCH:", ", ".join(different))
    sys.exit(1)
print("PARITY: all three tool objects match (not a host acceptance verdict)")
```

From that scratch directory, run (replace `1` with the **observed** preview
process exit, and `public plain` with the profile and inventory mode recorded
before the trial, not values inferred from either receipt). Use `candidates`
in place of `plain` if both invocations used `--document-candidates`:

```text
python -I compare_receipts.py baseline.json host.json 1 public plain
```

Comparison exit **0** means identical parsed objects (including matching
incomplete evidence); **1** names only the mismatching tools; **2** means
the comparison input was invalid (including a baseline with the wrong recorded
profile or candidate mode) and no parity decision was made. Matching receipts
from two incorrectly configured invocations must not establish parity for the
intended configuration. These
are comparison exits, not checker exits. A matching pair of incomplete
results is still incomplete audit evidence. If the host cannot expose
all three original objects, record INCONCLUSIVE instead of fabricating
`host.json`. This small comparison assumes trusted, ordinary JSON files;
it is not a full schema validator, a hostile-file parser, a provenance
check or proof of unchanged target files. Keep the original receipts local.

The development wire smoke also compares the full SDK-free `--check-all`
JSON envelope and process exit against independently observed stdio tool
results on synthetic fixtures, including incomplete results when the configured
root disappears. In a run containing this check, inspect the
`offline_suite_evidence_equal` and `offline_suite_missing_root_equal` fields of
the independent wire receipt; the latter is false when missing-root recovery
was not exercised. This is a local protocol comparison, not a real host trial.
The older immutable trial pin does not contain this check.

Complete, matching results show parity for that invocation, not general
host compatibility or repository quality. Check unchanged fixture files
separately and record the actual host outcome using the result record below.
Review the JSON for private paths or findings before sharing it; do not
upload a baseline or a raw host trace automatically.

## Local use versus directory distribution

**Submission requirements reviewed 2026-11-07; no submission made.**
Installing the experimental adapter with `claude mcp add` or
`codex mcp add` is a **manual local configuration**, not a packaged,
approved or published plugin. OpenAI's official
[desktop-only plugin submission rules](https://developers.openai.com/plugins/deploy/desktop-only)
currently limit **local stdio MCP submissions** to approved partners whose
organization is allowlisted. The
[plugin submission guide](https://developers.openai.com/plugins/deploy/submission)
also says an MCP server cannot later be added to an **already submitted
skills-only plugin** through a normal plugin update. These are **OpenAI
Plugin Directory rules**, not proof that local CLI registration works, nor
rules for an independent MCP Registry listing or Claude Code marketplace.

For now, test this adapter separately from BeautifulRepo's four-skill
development candidate. Do not promise a directory installation, a remote
ChatGPT connection or that any existing skills-only package will
automatically gain MCP tools. Publication, registration, eligibility checks
and external submissions remain outside this development trial and require
separate owner authorization.

## Install and connect (untested development instructions)

The official [MCP Python SDK](https://py.sdk.modelcontextprotocol.io/) v2
provides `MCPServer` and the modern `2026-07-28` discovery flow while
supporting legacy `initialize` clients. Version `2.3.0` was published to
[PyPI](https://pypi.org/project/mcp/2.3.0/) on 2026-10-02. Pin the package
and the *BeautifulRepo Git commit* during an independent installation trial;
do not substitute a floating branch and claim the results are reproducible.

### Reproduce an immutable development checkout (POSIX)

**Independent public-source SDK installation: PASS (2026-11-27).**
[PR #500](https://github.com/drevendev/BeautifulRepo/pull/500) added separate
[Ubuntu](https://github.com/drevendev/BeautifulRepo/actions/runs/45998714586/job/140504582902)
and [Windows](https://github.com/drevendev/BeautifulRepo/actions/runs/45998714586/job/140504583252)
CI jobs. Both fetched the exact source pin below into an empty directory,
verified detached HEAD, installed `mcp==2.3.0` without the pip cache in a
fresh Python 3.11 virtual environment, and passed that checkout's own smoke.
The logs confirm both SDK protocol lifecycles, all three checker-equivalent
tool calls on healthy/broken synthetic roots, unchanged fixture bytes,
unsafe-root and outside-alias refusal, and oversized-source recovery.
This is independent public-source **SDK** evidence from hosted CI, not a
literal execution of the shell blocks below, a third-party client test, or an
external-user/Claude Code/Codex installation.

**macOS independent installation: PASS (2026-12-11 UTC).**
The separate [macOS pinned public-source job](https://github.com/drevendev/BeautifulRepo/actions/runs/48720557984/job/149765644278)
in PR #644 fetched and verified `e6c2b3b9817cfbd79d81b44592453e8195819622`
in an empty checkout, using Python 3.11.9 on `macos-15-arm64` and an uncached
SDK `mcp==2.3.0` installation. Its own older SDK smoke passed both protocol
lifecycles and all three tools against direct CLI on healthy/broken fixtures,
with unchanged files, five unsafe startup roots refused, missing-root and
oversized-source recovery, outside-file alias refusal and active-session
symlink-root replacement refusal (no skips for those alias/root probes).
The source pin is unchanged. This older checkout does not establish support
for the newer resource, prompt, non-public profiles or independent wire client.
Neither macOS job tests Intel macOS, the literal host setup commands or a real
model host. Transitive dependencies are not locked by the SDK version pin alone.

This **source-checked procedure, refreshed 2026-11-24 (UTC), has not passed a fresh
Claude Code/Codex host installation**. Use a disposable environment. The
following full commit is a `master` snapshot containing both official-SDK
protocol smoke lifecycles, per-checker isolation, bounded child output,
missing-root and hard-link/symlink boundary tests, plus the Windows reparse
hardening and **both native junction regressions**: rejection of a redirected
root ([PR #347](https://github.com/drevendev/BeautifulRepo/pull/347)) and
rejection of a junction encountered *inside* the allowed checkout
([PR #349](https://github.com/drevendev/BeautifulRepo/pull/349)).
It also includes the extension-independent file-symlink preflight merged
in [PR #351](https://github.com/drevendev/BeautifulRepo/pull/351), and the
extension-independent FIFO/socket/device refusal merged in
[PR #425](https://github.com/drevendev/BeautifulRepo/pull/425). The refreshed
pin also includes the five distinct path-free budget refusal reasons from
[PR #465](https://github.com/drevendev/BeautifulRepo/pull/465) and the real
SDK oversized-source refusal and same-session recovery from
[PR #466](https://github.com/drevendev/BeautifulRepo/pull/466).
On the #466 PR head `0c90f283c86d5f18c3dda56cb6d6367a70f8724c`,
[Quality CI](https://github.com/drevendev/BeautifulRepo/actions/runs/45288349637)
and [MCP protocol CI](https://github.com/drevendev/BeautifulRepo/actions/runs/45288349620)
completed successfully, including both Linux and Windows MCP jobs. The adapter,
protocol smoke, three checker modules, combined CLI and MCP workflow have
identical Git blob identities at that PR head and the new installation pin.
This is PR-head SDK evidence, not a new run on the squash-merge SHA.
The previous `2724555bee2629397cb2b23449ba30eed8f718c1` pin is historical and
predates the new budget diagnostics and recovery test.

On the **PR #425 head** `b50ef4e3f0aa1d14daa00467913589156282805e`,
[Quality CI](https://github.com/drevendev/BeautifulRepo/actions/runs/44576851080)
completed 6/6 and [MCP protocol CI](https://github.com/drevendev/BeautifulRepo/actions/runs/44576851023)
completed 2/2. Those are tests of the PR head, **not** fresh CI on the
squash-merge commit pinned below, a clean external installation, or model-host
acceptance.
On the PR #349 head, [Windows Quality CI](https://github.com/drevendev/BeautifulRepo/actions/runs/43167429218)
executed the native junction tests successfully (not skipped); that is
**PR-head CI evidence**, not a fresh test on this squash-merge SHA or an
installed Claude Code/Codex host. Mocked tests additionally cover unknown
Windows reparse metadata. Arbitrary NTFS reparse types and concurrent path
replacement remain untested. The older `ed1e70c` trial predates the internal-junction fix; the former
`2f0e0e8` trial predates the non-Markdown symlink fix. Neither older
checkout should be reused when testing the current documented boundary.
This commit is **not a released MCP version**:

[BeautifulRepo `e6c2b3b9817cfbd79d81b44592453e8195819622`](https://github.com/drevendev/BeautifulRepo/commit/e6c2b3b9817cfbd79d81b44592453e8195819622).

Run these commands in a **disposable shell** from a writable, empty parent
directory on macOS/Linux with Git and Python 3.11+ installed. Each setup
step exits the shell on failure; do not continue with an older checkout or
virtual environment after a failed command.

```sh
git clone https://github.com/drevendev/BeautifulRepo.git || exit 1
cd BeautifulRepo || exit 1
git checkout --detach e6c2b3b9817cfbd79d81b44592453e8195819622 || exit 1
test "$(git rev-parse HEAD)" = "e6c2b3b9817cfbd79d81b44592453e8195819622" || exit 1
python3 -m venv ../beautifulrepo-mcp-venv || exit 1
../beautifulrepo-mcp-venv/bin/python -m pip install "mcp==2.3.0" || exit 1
../beautifulrepo-mcp-venv/bin/python -I -B integrations/mcp_protocol_smoke.py || exit 1
BR_PYTHON="$(cd ../beautifulrepo-mcp-venv/bin && pwd -P)/python" || exit 1
BR_SERVER="$(pwd -P)/integrations/mcp_server.py" || exit 1
BR_ROOT="$(pwd -P)/tests/fixtures/agent-repos/healthy" || exit 1
```

The `test` command stops this POSIX procedure if the checkout is not
**exactly** the 40-character commit above; do not silently substitute a
newer `master`. A failed clone, checkout, environment creation, SDK install
or protocol smoke also stops the procedure before host registration. The smoke runs the real SDK **without a model** against
temporary synthetic repositories. It requires package download for installation; run it only if you accept the
environment/network implications. A smoke PASS validates protocol wiring,
**not** either model host. The sample `BR_ROOT` is a checked-in **synthetic**
fixture; replace it with the physical absolute path of a trusted, ordinary
repository only after reviewing data-sharing implications. The three
variables must be used in the same shell session, or replaced by their
absolute values later. Avoid private repository data during initial tests.

### Windows PowerShell: immutable source and SDK preflight (unverified host)

The POSIX `bin/python` path above is **not** a Windows path. For an
isolated PowerShell trial on Windows, use a Python **3.11+** launcher and
Git. This example selects Python 3.11; if only a newer supported version
is installed, change `py -3.11` to the installed launcher selection.
These exact setup commands have **not** been executed in a real Windows
Claude Code or Codex host. The separate Windows CI SDK smoke is not host
installation or model-tool-call acceptance.

Run in a writable, empty, disposable parent directory and paste the whole
block at once. The dot-sourced block retains the variables on success, but
stops on failed native commands or failed directory/path resolution. Do not
run registration after any setup error, including when reusing a shell with
old variables. Native exit codes are checked explicitly rather than assuming
`$ErrorActionPreference` catches them:

```powershell
. {
    $pin = 'e6c2b3b9817cfbd79d81b44592453e8195819622'
    Get-Command git, py -ErrorAction Stop | Out-Null
    git clone https://github.com/drevendev/BeautifulRepo.git
    if ($LASTEXITCODE -ne 0) { throw 'Clone failed' }
    Set-Location BeautifulRepo -ErrorAction Stop
    git checkout --detach $pin
    if ($LASTEXITCODE -ne 0) { throw 'Checkout failed' }
    $actual = git rev-parse HEAD
    if ($LASTEXITCODE -ne 0) { throw 'Git SHA lookup failed' }
    $actual = "$actual".Trim()
    if ($actual -ne $pin) { throw 'Unexpected Git SHA' }
    py -3.11 -m venv ..\beautifulrepo-mcp-venv
    if ($LASTEXITCODE -ne 0) { throw 'Venv creation failed' }
    $brPython = (Resolve-Path ..\beautifulrepo-mcp-venv\Scripts\python.exe -ErrorAction Stop).Path
    & $brPython -m pip install 'mcp==2.3.0'
    if ($LASTEXITCODE -ne 0) { throw 'SDK install failed' }
    & $brPython -I -B .\integrations\mcp_protocol_smoke.py
    if ($LASTEXITCODE -ne 0) { throw 'SDK smoke failed' }
    $brServer = (Resolve-Path .\integrations\mcp_server.py -ErrorAction Stop).Path
    $brRoot = (Resolve-Path .\tests\fixtures\agent-repos\healthy -ErrorAction Stop).Path
}
```

Keep the variables in the **same PowerShell session** for the host
registration examples below. `Resolve-Path` returns drive-qualified
absolute paths, including when the parent directory contains spaces.
An SDK smoke success is **not** a host connection or model-tool-call PASS.
Do not test on a confidential repository or assume a fresh install succeeds
just because these source-reviewed commands are provided.

### Prepare two separate synthetic roots for the host trial

The SDK smoke uses temporary fixtures; it does not prepare the roots for
your host session. The committed `broken-links` fixture also contains
`docs/missing.md` deliberately, so running against the checked-in fixture
as-is is not a broken-link trial. Do not remove anything from the server
source checkout.

After the immutable setup above, while still in the pinned server checkout,
save the following as `prepare_trial.py` in the disposable **parent**
directory (outside the checkout). Run it once from the checkout using the
prepared interpreter (`"$BR_PYTHON" -I -B ../prepare_trial.py` on POSIX or
`& $brPython -I -B ..\prepare_trial.py` in PowerShell). Stop on failure.

```python
from pathlib import Path
import shutil

source = Path.cwd() / "tests" / "fixtures" / "agent-repos"
trial = Path.cwd().parent / "beautifulrepo-mcp-fixtures"
trial.mkdir()  # Stop if a previous trial already exists.
for name in ("healthy", "broken-links"):
    shutil.copytree(source / name, trial / name)
(trial / "broken-links" / "docs" / "missing.md").unlink()
for name in ("healthy", "broken-links"):
    print((trial / name).resolve())
```

Record the two printed absolute roots. The second copy now has a missing
local Markdown destination. Do not substitute symlinks or hard links.
If preparation fails partway through, inspect the disposable directory;
do not use partial fixtures or silently reuse an old trial.

#### Capture a repeatable fixture snapshot

Use this standard-library recipe on the small, disposable synthetic roots
only. Save it as `snapshot_trial.py` in the same private scratch directory
as the preparation script, outside both roots. It records relative directory
and file names, including empty directories, and SHA-256 of file bytes.
It refuses encountered symlinks, Windows reparse points, hard-linked files
and non-regular files rather than following them.

```python
import hashlib
import json
from pathlib import Path
import stat
import sys


def is_alias(info):
    return (stat.S_ISLNK(info.st_mode)
            or getattr(info, 'st_file_attributes', 0)
            & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def scan(directory):
    for child in sorted(directory.iterdir()):
        info = child.lstat()
        if is_alias(info):
            raise ValueError('alias')
        name = child.relative_to(root).as_posix()
        if stat.S_ISDIR(info.st_mode):
            inventory[name] = {'kind': 'directory'}
            scan(child)
        elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
            with child.open('rb') as handle:
                inventory[name] = {'kind': 'file',
                                   'sha256': hashlib.file_digest(handle, 'sha256').hexdigest()}
        else:
            raise ValueError('not an ordinary single-link file')


try:
    root = Path(sys.argv[1])
    if (not root.is_absolute() or not root.is_dir()
            or root != root.resolve() or is_alias(root.lstat())):
        raise ValueError('expected an absolute, resolved root')
    output = Path(sys.argv[2])
    if output.resolve().is_relative_to(root):
        raise ValueError('snapshot belongs outside the fixture')
    inventory = {}
    scan(root)
    with output.open('x', encoding='utf-8', newline='\n') as handle:
        json.dump(inventory, handle, sort_keys=True, ensure_ascii=True)
        handle.write('\n')
except (OSError, ValueError, IndexError, RecursionError):
    sys.exit('Snapshot failed; do not infer unchanged files')
```

Before starting the host, create a fresh snapshot for the selected root:

```text
"/absolute/python" -I -B "/absolute/snapshot_trial.py" "/absolute/fixture" "/absolute/scratch/before.json"
```

Use PowerShell's `&` operator before the interpreter on Windows. The output
must be outside **both** target roots. A nonzero process exit means no usable
snapshot; do not reuse an old output or a partially written file. Existing
output is refused. After closing the host and confirming registration
removal, repeat with the same root and a new `after.json` path. Compare the
two successful snapshots with the prepared interpreter:

```text
"/absolute/python" -I -c "from pathlib import Path; import sys; sys.exit(0 if Path(sys.argv[1]).read_bytes() == Path(sys.argv[2]).read_bytes() else 1)" "/absolute/scratch/before.json" "/absolute/scratch/after.json"
```

Exit zero means the saved inventories and content digests match; any other
exit must be investigated. Use distinct receipt filenames for each fixture
and host. This compares endpoint file names and bytes only, not timestamps,
permissions, transient writes, changes outside the root or concurrent
filesystem replacement. It is not a sandbox or continuous write monitor.
Keep the snapshots private and do not infer host acceptance from equality.

#### Establish direct checker receipts

Before registering a host, record the file inventory and SHA-256 digests
of each prepared root and establish independent checker receipts. The
**older immutable source** supports the combined audit CLI even though
it lacks the newer MCP preview flags. For each root run the following
command with its absolute path and the prepared interpreter, replacing
the placeholders and repeating with `entry_points`, `markdown_links`
and `html_navigation` as the `--only` value:

```text
"/absolute/python" -I -B "/absolute/BeautifulRepo/tools/audit_bundle.py" "/absolute/fixture" --format json --fail-on never --only markdown_links
```

Use PowerShell's `&` call operator before the interpreter path on Windows.
Keep the six JSON receipts and process exits outside both target roots.
Expected complete exits (in entry-point / Markdown / HTML order) are
`0 / 0 / 0` for healthy and `0 / 1 / 1` for the deliberately broken copy;
the latter link diagnostics should identify `docs/missing.md`. These
are expected fixture outcomes, not fresh host observations. Stop if
the direct receipts disagree or report incomplete evidence. Compare
each host result's `evidence` with the direct JSON `checks` record for
the corresponding checker, and its `exit_code` with the observed process
exit. Entry-point exit zero is not a claim of no findings.

Run **separate host sessions** for the two roots: the server fixes its
root at startup. Set `BR_ROOT` (POSIX) or `$brRoot` (PowerShell) to the
printed healthy root before the registration instructions below. After
the healthy calls, close the host, remove only that trial registration
and confirm removal; then set the variable to the broken root and repeat
the scope/name preflight, registration, discovery and calls. Do not reuse
a session with the old root or edit its files to simulate another target.
Compare final inventories and digests against the corresponding initial
ones, record the cleanup of each registration, and retain separate
receipts for both roots. Repeat with the other host independently.

### Claude Code: local-scope stdio entry (host run unverified)

The [official Claude Code MCP guide](https://code.claude.com/docs/en/mcp)
documents `claude mcp add --transport stdio <name> -- <command> [args...]`
and [local scope](https://code.claude.com/docs/en/mcp#local-scope)
(rechecked **2026-11-25**). Local registration belongs to the project in
which the command runs; it is not a user-wide registration. With the absolute
paths from the successful preparation block, first enter the synthetic target
and run registration there. Use the same starting directory for the host
session and removal. Do not register from the server source checkout and then
assume a session started in another project can see the entry.

**Before registering either shell variant:** use a disposable host profile with
only trusted, authorized MCP configuration. Enter the synthetic target first
and inspect the existing local, project, user and applicable managed server
configuration. Stop if `beautifulrepo-audit` already exists in any scope;
never overwrite or shadow another trial. With that trusted configuration,
run `claude mcp list` in the target directory and stop on a command failure,
name collision or unexplained configuration warning. This is a manual
preflight, not an atomic name reservation. The official [scope precedence
and server status reference](https://code.claude.com/docs/en/mcp#scope-hierarchy-and-precedence)
(rechecked 2026-11-29) explains why a same-name local entry can change the
server selected for this project. The list command may attempt connections
to configured servers; do not use it to inspect an untrusted profile.
A missing name in the list alone is not proof that all scopes are clear.

```sh
cd "$BR_ROOT" || exit 1
claude --version || exit 1
claude mcp add --scope local --transport stdio beautifulrepo-audit -- \
  "$BR_PYTHON" -I -B "$BR_SERVER" --root "$BR_ROOT" || exit 1
claude mcp list || exit 1
claude mcp get beautifulrepo-audit || exit 1
```

For a **Windows PowerShell** host trial, use the variables from the Windows
preparation block instead of the POSIX environment variables:

```powershell
. {
    Set-Location -LiteralPath $brRoot -ErrorAction Stop
    claude --version
    if ($LASTEXITCODE -ne 0) { throw 'Claude version lookup failed' }
    claude mcp add --scope local --transport stdio beautifulrepo-audit -- $brPython -I -B $brServer --root $brRoot
    if ($LASTEXITCODE -ne 0) { throw 'Local registration failed' }
    claude mcp list
    if ($LASTEXITCODE -ne 0) { throw 'MCP list failed' }
    claude mcp get beautifulrepo-audit
    if ($LASTEXITCODE -ne 0) { throw 'MCP get failed' }
}
```

These are unverified host commands, not an observed installation.
Only after successful registration, start **Claude Code** from that same
directory and inspect `/mcp` for a connected server and the three named tools.
If the entry is missing, check the current project and configuration scope
before diagnosing the server protocol. Inspect the reported connection status
and the `get` result: the local entry must use the intended absolute Python,
server script and synthetic root, with `-I -B` and `--root` in the argument
vector. Stop on a different entry, failed connection, pending approval or
unexplained warning even if the CLI exits zero. A failed directory change or
command is a stop condition, not a reason to reuse an old registration.
A successful `add` or `list` alone is **only configuration evidence**. Actual acceptance still needs
an observed `tools/list` and `tools/call` via the host, with the version,
tool results, exact commit and file snapshot recorded. Model invocation may
consume subscription usage or paid tokens; obtain appropriate authorization.

Close the host session, then undo the **local** registration from the same
project directory using `claude mcp remove beautifulrepo-audit --scope local`.
Remove only an entry you verified was created by this trial. If setup failed
partway through, inspect the configuration first; do not remove a pre-existing
entry that belongs to another trial. Check that removal succeeds and run
`claude mcp list` there to confirm the trial entry is gone. If a same-name
entry remains visible, stop and inspect its scope rather than deleting it. Do not commit a machine-specific `.mcp.json` to a public project
or use `--scope project` to bypass workspace approval.

### Codex CLI: stdio entry (host run unverified)

The [Codex MCP documentation](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)
documents `codex mcp add <name> -- <command>` and a shared
`~/.codex/config.toml` configuration for local Codex clients (rechecked
**2026-11-25**). With the same variables from successful preparation, use a
**separate host trial**. Before running either block below, run `codex mcp list`
and inspect the result. Stop if the command fails or `beautifulrepo-audit`
already exists; do not replace another trial's configuration. Use a disposable
configuration if needed. Only proceed if the name is unused.

```sh
codex --version || exit 1
codex mcp add beautifulrepo-audit -- \
  "$BR_PYTHON" -I -B "$BR_SERVER" --root "$BR_ROOT" || exit 1
codex mcp list || exit 1
codex mcp get beautifulrepo-audit || exit 1
```

Only after every command in the chosen block succeeds, start a new local
Codex session and inspect `/mcp` for the configured server and tools. Stop
on any command failure; do not infer discovery from a stale entry. `codex mcp add` changes your user configuration:
do **not** confuse this with a repository-scoped or cloud plugin install.
Configuration visible in the CLI is not evidence of a host tool invocation.
Record actual calls and `PASS/FAIL/INCONCLUSIVE` separately from the Claude
Code run; do not use model calls without usage/cost authorization.
After closing the host, remove only the entry created for this trial with
`codex mcp remove beautifulrepo-audit`, check the command succeeds, and run
`codex mcp list` to confirm removal. If setup failed partway through, inspect
configuration before cleanup; never remove an entry that was already present.

For a **Windows PowerShell** host trial, using the same `$brPython`,
`$brServer`, and `$brRoot` variables from the Windows preparation block:

```powershell
. {
    Get-Command codex -ErrorAction Stop | Out-Null
    codex --version
    if ($LASTEXITCODE -ne 0) { throw 'Codex version lookup failed' }
    codex mcp add beautifulrepo-audit -- $brPython -I -B $brServer --root $brRoot
    if ($LASTEXITCODE -ne 0) { throw 'MCP registration failed' }
    codex mcp list
    if ($LASTEXITCODE -ne 0) { throw 'MCP list failed' }
    codex mcp get beautifulrepo-audit
    if ($LASTEXITCODE -ne 0) { throw 'MCP get failed' }
}
```

Neither Windows host setup nor a real legacy model-host lifecycle has been
verified here. The separate SDK smoke exercises legacy `initialize` but is
**not** evidence that Claude Code or Codex uses that lifecycle.

### Report a real host result

Copy the [editable host trial evidence record](../templates/MCP_HOST_TRIAL.template.md)
for each host and installed source revision. Fill both root columns separately:
registration and discovery on the healthy root do not establish discovery on
the broken root. Close and remove the first trial's registration before starting
the second. Keep direct checker receipts, file snapshots and cleanup distinct. A matching incomplete receipt or a host's prose summary is not a
completed tool check. Use the commands available at the installed revision;
do not assume newer development preview flags exist at the immutable trial pin.

Record host/CLI version, OS, Python and MCP SDK version, the **installed**
Git SHA, each configured absolute root, actual discovered tool names for each
session, negotiated protocol version (if exposed), all three synthetic tool
calls per root, whether either target changed, raw error if present, and a result of
`PASS`, `FAIL`, or `INCONCLUSIVE`. Review/redact paths and content before
sharing a trace. See [#255](https://github.com/drevendev/BeautifulRepo/issues/255)
for acceptance criteria. No claim of Claude Code or Codex host success is made here.

## Automated SDK protocol smoke (not host acceptance)

The optional [MCP workflow](../.github/workflows/mcp-protocol.yml) runs the
same pinned Python 3.11 / `mcp==2.3.0` protocol exercise independently on
`ubuntu-latest`, `windows-latest` and `macos-15` (Apple silicon). The jobs use GitHub's official
[OS matrix pattern](https://docs.github.com/en/actions/tutorials/build-and-test-code/python)
and `fail-fast: false` so each platform has its own outcome. Inspect **each** job result and log: on Windows,
symlink creation may be reported as **untested**, which is not symlink
coverage. This smoke does not create a native Windows junction (that has a
separate Windows-only source-level regression), does not run an actual
Claude Code or Codex host, and does not establish model behavior or an external
user's installation. The workflow also runs the independent pinned-source
jobs described above; their source revision is distinct from the workflow's
candidate checkout. Record each tested operating system, architecture and
source SHA before claiming cross-platform protocol PASS.

An opt-in [real-protocol smoke script](../integrations/mcp_protocol_smoke.py)
and [focused GitHub Actions workflow](../.github/workflows/mcp-protocol.yml)
install the pinned `mcp==2.3.0` SDK in a disposable CI environment,
launch the actual server over stdio and check **both** protocol lifecycles:
modern `server/discover` (`2026-07-28`, SDK `mode="auto"`) and legacy
`initialize` (`2025-11-25`, SDK `mode="legacy"`). For each connection it
checks the negotiated version, `tools/list`, all three `tools/call` results
against direct offline checkers, and unchanged healthy/broken synthetic
fixture files. In the current development checkout, look for `MCP synthetic receipt`
JSON lines in the SDK smoke log: one for each healthy, broken-HTML-anchor and
broken-Markdown-link fixture in each SDK lifecycle. They contain selected observed
`tools/call` fields, a direct CLI comparison, the first link diagnostic (if any),
and unchanged fixture evidence. These are synthetic SDK results, not raw wire
traces, model-host results or evidence for the older immutable installation pin.
Check the actual run and source revision before quoting any receipt.
The current development smoke also passes unexpected `root` and `path`
arguments pointing at a second synthetic repository with different direct
CLI evidence. In both SDK lifecycles, each of the three tools must reject
the argument without structured data or return the configured root's exact
result; a subsequent argument-free call must still work. Look for the
`MCP synthetic argument-scope receipt` line for observed outcome counts.
Both fixtures must remain unchanged. This is a result-routing regression,
not proof that no unrelated filesystem read occurred, and does not apply
to the older immutable installation pin. See the SDK's
[tool-error handling](https://py.sdk.modelcontextprotocol.io/v2/advanced/low-level-server/)
for the distinction between argument validation and low-level handlers. The smoke
also exercises real-process refusal of relative, missing, home and filesystem
roots, plus a symlink root where the platform permits creating one. While an
MCP client stays connected, the test temporarily renames its synthetic target
and requires **incomplete** results for all three tools in both lifecycles; the
directory is restored and its bytes rechecked. The pinned development smoke
also creates a synthetic file **outside** the repository, exposes it as a
hard-linked `LICENSE` and as an outside-pointing Markdown symlink, and demands
`incomplete` (exit 2) from **all three tools** through both SDK lifecycles.
Link creation that a platform does not permit is explicitly reported as
**untested**, not PASS. This is a protocol-level boundary regression, not proof
of resistance to concurrent filesystem replacement. The immutable host-trial checkout pinned above includes these smoke
cases. At the refreshed pin, the real SDK smoke also adds a synthetic
Markdown file one byte over the 2 MiB per-file limit during each healthy
session, requires the exact path-free incomplete response from all three
tools, removes the file, and checks recovery against separate direct CLI
runs in the same session. This exercises one production budget, not all five
limits over the wire; the historical November 19 pin lacks this test.
The development smoke also includes a small **independently implemented
JSON-RPC client** using Python's standard-library subprocess streams,
rather than the SDK's client. It sends newline-delimited UTF-8 messages.
The original [#539](https://github.com/drevendev/BeautifulRepo/pull/539)
legacy probe negotiated `2025-11-25` via `initialize`, sent the initialized
notification and listed and invoked all three tools on healthy and
broken-Markdown synthetic fixtures. It follows the official
[legacy lifecycle](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle),
[stdio transport](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
and [tool messages](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)
(source-checked 2026-12-01).
The current development probe also exercises modern `2026-07-28`
`server/discover` and per-request metadata. Both protocol paths now run
the five-scenario matrix documented above, compare structured results
with the direct CLI and check unchanged final fixture bytes and clean stdio
shutdown. Look for `MCP synthetic independent wire receipt` in candidate
CI logs; no PASS is implied by the existence of the test.
It is a deliberately small, single-request-at-a-time probe, not a general
MCP client or a Claude Code/Codex host trial. The SDK is still required on
the **server** side. This probe is not part of the older immutable
installation pin.

The SDK's own clients are not independent Claude Code or Codex hosts. Run locally
with the optional SDK installed:

```sh
python -I -B integrations/mcp_protocol_smoke.py
```

The workflow runs on MCP/tool changes and is additional evidence, **not**
an invented repository protection gate. Record the actual CI output/version
before claiming a PASS. Denied-root checks do not prove defenses against
concurrent filesystem replacement or hostile mounts, and missing-root tests
do not measure a checker timeout. The SDK-client smoke demonstrates the pinned SDK's own modern and legacy
stdio modes. The separate standard-library probe additionally verifies a narrow
independent JSON-RPC client using both protocol eras on the candidate
checkout; it does not establish general third-party client compatibility. The candidate-checkout smoke alone is not a clean install from an immutable
public commit. The separate pinned-source jobs supply that SDK installation
evidence, but neither job type is a Claude Code/Codex host session, model
invocation, or external-user trial.
See [#255](https://github.com/drevendev/BeautifulRepo/issues/255) for
the remaining acceptance requirements.

## Check and grade before release

Run source-level adapter regressions with the ordinary repository test suite:

```sh
python -m unittest discover -s tests -v
python -I tools/audit_bundle.py /absolute/path/to/synthetic-fixture --format json
```

Source-level tests check path refusal (including non-Markdown special-file
metadata on all platforms and native FIFO refusal on POSIX), fixed subprocess
arguments, timeout behavior, incomplete evidence and one actual broken-link
fixture. On Windows, the
`test_real_windows_junction_ancestor_rejected_before_any_checker`
regression additionally attempts to create a **real directory junction** with
[`mklink /J`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/mklink)
and checks that both a junction root and a nested root through it are refused
**before** a checker launches, without changing synthetic source bytes.
The companion `test_real_windows_internal_junction_fails_closed` regression
creates a junction **inside** the allowed checkout and confirms every tool
returns incomplete evidence before starting a checker. Both tests skip on
non-Windows systems or when junction creation is unavailable: inspect the
named tests' actual CI statuses rather than counting skips as NTFS coverage.
The PR #349 Windows run above executed both native tests, but the pinned merge
commit has not been independently installed in Claude Code or Codex. These
tests do **not** cover arbitrary NTFS reparse-point types, host/model discovery,
or concurrent filesystem swaps. They are **not** protocol tests.

For MCP acceptance, confirm the SDK smoke passes for both protocol eras,
including negotiated versions, `tools/list` and `tools/call` on good and
broken synthetic repositories. Also inspect the independent wire
receipts for both protocol eras on the candidate checkout. Neither probe verifies a third-party
model host. Then connect actual
Claude Code and Codex hosts independently and record fresh install/discovery
and real tool invocations; follow [issue #255](https://github.com/drevendev/BeautifulRepo/issues/255).
Do not describe either client as supported until tested. Do not run paid model
sessions without separate authorization.

**Uninstall:** remove the MCP client entry/connection, stop the stdio child,
then delete the isolated environment. This does not delete or edit the target
repository. Treat tool results as potentially private local file-path
information; never publish host transcripts without review.
