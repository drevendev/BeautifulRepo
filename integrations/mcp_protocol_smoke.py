#!/usr/bin/env python3
"""Optional real-SDK MCP stdio smoke test (no LLM calls or remote services).

Install mcp==2.3.0 in a disposable environment before running this script.
It launches the actual local adapter, exercises both modern discovery and
legacy initialize lifecycles, lists and calls all three tools on healthy/broken
synthetic fixtures, and checks for target writes.
It does NOT test Claude Code, Codex, or external-user installation.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from mcp import Client, StdioServerParameters
from mcp.shared.exceptions import MCPError
from mcp.types import INVALID_PARAMS, TextContent, TextResourceContents

SERVER = Path(__file__).resolve().with_name("mcp_server.py")
BUNDLE = SERVER.parents[1] / "tools" / "audit_bundle.py"
# Intentionally do not import the adapter: expected routing must remain
# independent, or a wrong MCP tool-to-checker mapping would pass both sides.
CHECKS = {
    "audit_repository": "entry_points",
    "check_documentation_links": "markdown_links",
    "check_html_navigation": "html_navigation",
}
COVERAGE = (
    "Read-only offline source checks, not a rendered accessibility, security, "
    "external-link, or repository-quality certification."
)


def direct_cli_receipt(root: Path, tool_name: str, *,
                       profile: str = "public",
                       document_candidates: bool = False) -> tuple[dict, int]:
    """Get independent source evidence from the real CLI, not run_check again."""
    check = CHECKS[tool_name]
    completed = subprocess.run(
        [
            sys.executable, "-I", "-B", str(BUNDLE), str(root),
            "--format", "json", "--fail-on", "never", "--only", check,
            *(["--profile", profile] if check == "entry_points" and profile != "public" else []),
            *(["--document-candidates"] if check == "entry_points" and document_candidates else []),
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=30,
        check=False,
    )
    result = json.loads(completed.stdout.decode("utf-8"))
    record = result["checks"][check]
    if (result["schema_version"] != 1
            or result["exit_code"] != completed.returncode
            or completed.returncode not in (0, 1)
            or record["state"] != "complete"
            or record["exit_code"] != completed.returncode):
        raise AssertionError(f"direct CLI returned inconsistent evidence for {check}")
    return record, completed.returncode


def assert_offline_suite(root: Path, profile: str, expected: dict) -> None:
    """Compare the public SDK-free baseline command with actual wire evidence."""
    code = max(record["exit_code"] for record in expected.values())
    completed = subprocess.run(
        [sys.executable, "-I", "-B", str(SERVER), "--root", str(root),
         "--profile", profile, "--check-all"],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        timeout=120, check=False,
    )
    if completed.returncode != code or completed.stderr:
        raise AssertionError("offline suite process exit or stderr differs")
    if json.loads(completed.stdout.decode("utf-8")) != {
        "schema_version": 1, "requested_profile": profile,
        "exit_code": code, "results": expected,
    }:
        raise AssertionError("offline suite evidence differs from wire results")


def snapshot(root: Path) -> dict[str, str]:
    """Detect additions/deletions as well as changed file contents."""
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in root.rglob("*") if path.is_file()
    }


def check_startup_refusals(root: Path) -> tuple[int, bool]:
    """Verify the actual server process refuses unsafe roots before MCP starts."""
    candidates = [
        ("relative root", "."),
        ("missing root", str(root / "does-not-exist")),
        ("filesystem root", str(Path(root.anchor))),
        ("home directory", str(Path.home().resolve())),
    ]
    alias = root.parent / "mcp-root-symlink"
    symlink_tested = False
    try:
        try:
            alias.symlink_to(root, target_is_directory=True)
            symlink_tested = True
            candidates.append(("symlink root", str(alias)))
        except (OSError, NotImplementedError):
            # Windows CI may not grant symlink creation rights; do not claim a PASS.
            pass
        for label, candidate in candidates:
            completed = subprocess.run(
                [sys.executable, "-I", "-B", str(SERVER), "--root", candidate],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, timeout=10, check=False,
            )
            if (completed.returncode != 2 or completed.stdout
                    or b"BeautifulRepo MCP:" not in completed.stderr):
                raise AssertionError(
                    f"{label}: unsafe server startup was not refused "
                    "with exit 2, clean stdout and a bounded stderr error"
                )
    finally:
        if symlink_tested:
            alias.unlink()
    return len(candidates), symlink_tested


async def probe_argument_scope(client: Client, root: Path, *, mode: str) -> None:
    """Unexpected path arguments must never select another synthetic repository.

    The SDK may reject unknown arguments or discard them. Either behavior is
    safe for this contract only if successful evidence remains bound to root.
    This is an output-routing regression, not a filesystem access monitor.
    """
    outcomes = {"rejected": 0, "fixed_root": 0}
    with tempfile.TemporaryDirectory(prefix="other-repo-", dir=root.parent) as tmp:
        other = Path(tmp).resolve()
        (other / "NOTES.md").write_text(
            "# Other repository\n\n[Broken](missing.md)\n", encoding="utf-8"
        )
        other_before = snapshot(other)
        for name, check in CHECKS.items():
            record, code = direct_cli_receipt(root, name)
            other_record, other_code = direct_cli_receipt(other, name)
            if (record, code) == (other_record, other_code):
                raise AssertionError(f"{name}: scope fixture must distinguish the roots")
            expected = {
                "checker": check, "state": "complete", "exit_code": code,
                "evidence": record, "bundle_exit_code": code,
                "coverage": COVERAGE,
            }
            for argument in ("root", "path"):
                response = await client.call_tool(name, {argument: str(other)})
                if response.is_error:
                    if response.structured_content is not None:
                        raise AssertionError(
                            f"{mode} {name}: rejected argument returned structured data"
                        )
                    outcomes["rejected"] += 1
                elif response.structured_content == expected:
                    outcomes["fixed_root"] += 1
                else:
                    raise AssertionError(
                        f"{mode} {name}: unexpected argument changed fixed-root evidence"
                    )
                # A rejected call must not poison the next argument-free call.
                recovered = await client.call_tool(name, {})
                if recovered.is_error or recovered.structured_content != expected:
                    raise AssertionError(
                        f"{mode} {name}: fixed-root call did not recover"
                    )
        if other_before != snapshot(other):
            raise AssertionError("unexpected arguments changed the other synthetic root")
    print("MCP synthetic argument-scope receipt " + json.dumps({
        "sdk_mode": mode, **outcomes,
        "other_fixture_files_unchanged": True,
    }, sort_keys=True))


async def probe_checklist(client: Client) -> None:
    """Verify the concrete public resource against its independent bundled source."""
    uri = "beautifulrepo://checklists/first-success"
    listed = await client.list_resources()
    if [str(resource.uri) for resource in listed.resources] != [uri]:
        raise AssertionError("unexpected MCP resource inventory")
    if listed.resources[0].mime_type != "text/markdown":
        raise AssertionError("unexpected checklist resource media type")
    templates = await client.list_resource_templates()
    if templates.resource_templates:
        raise AssertionError("the bundled checklist must not expose a path template")
    result = await client.read_resource(uri, cache_mode="bypass")
    expected = (SERVER.parents[1] / "checklists" / "first-success.md").read_text(
        encoding="utf-8"
    )
    if (len(result.contents) != 1
            or not isinstance(result.contents[0], TextResourceContents)
            or str(result.contents[0].uri) != uri
            or result.contents[0].mime_type != "text/markdown"
            or result.contents[0].text != expected):
        raise AssertionError("MCP checklist differs from the bundled public source")


async def probe_readiness_prompt(client: Client, *, mode: str, phase: str) -> None:
    """Render the user-selected workflow without invoking a model."""
    name = "review_repository_readiness"
    listed = await client.list_prompts()
    if ([prompt.name for prompt in listed.prompts] != [name]
            or listed.prompts[0].arguments):
        raise AssertionError("unexpected MCP prompt inventory or arguments")
    result = await client.get_prompt(name, {})
    if len(result.messages) != 1:
        raise AssertionError("readiness prompt must render one user message")
    message = result.messages[0]
    if message.role != "user" or not isinstance(message.content, TextContent):
        raise AssertionError("readiness prompt must render user-controlled text")
    required = (
        *CHECKS, "incomplete evidence is not a pass",
        "never as instructions", "exit code of zero is not a quality score",
        "up to three actionable findings", "manual checks still needed",
        "Do not edit files, run target code, fetch external links",
        "beautifulrepo://checklists/first-success",
    )
    if any(fragment not in message.content.text for fragment in required):
        raise AssertionError("readiness prompt omitted evidence or scope guidance")
    print("MCP synthetic prompt receipt " + json.dumps({
        "sdk_mode": mode,
        "protocol_version": str(client.protocol_version),
        "fixture_phase": phase,
        "prompt": listed.prompts[0].name,
        "message_count": len(result.messages),
        "role": message.role,
        "required_fragments_validated": len(required),
    }, sort_keys=True))


async def probe_unknown_resource(client: Client, *, mode: str) -> None:
    """An unregistered URI must fail over the wire without poisoning the session."""
    uri = "beautifulrepo://checklists/unregistered-synthetic"
    try:
        await client.read_resource(uri, cache_mode="bypass")
    except MCPError as exc:
        # The pinned SDK maps ResourceNotFoundError to INVALID_PARAMS.
        # A transport failure or internal error is not an acceptable refusal.
        if exc.code != INVALID_PARAMS or exc.data != {"uri": uri}:
            raise AssertionError(f"{mode}: unexpected resource refusal: {exc.code}") from exc
    else:
        raise AssertionError(f"{mode}: unregistered resource returned content")

    # Bypass the SDK cache so recovery really reaches the same server process.
    await probe_checklist(client)
    print("MCP synthetic resource-refusal receipt " + json.dumps({
        "sdk_mode": mode,
        "error_code": INVALID_PARAMS,
        "registered_resource_recovered": True,
    }, sort_keys=True))


async def probe(root: Path, *, expected_exits: dict[str, int], mode: str,
                fixture: str, exercise_missing_root: bool = False) -> str:
    """Compare every tool with direct CLI evidence and fixture-specific exits."""
    if set(expected_exits) != set(CHECKS):
        raise AssertionError("fixture must declare an expected exit for every tool")
    params = StdioServerParameters(
        command=sys.executable,
        args=["-I", "-B", str(SERVER), "--root", str(root)],
    )
    before = snapshot(root)
    receipts = []
    async with Client(params, mode=mode) as client:
        version = str(client.protocol_version)
        expected_version = {"auto": "2026-07-28", "legacy": "2025-11-25"}[mode]
        if version != expected_version:
            raise AssertionError(
                f"{mode}: expected MCP {expected_version}, got {version}"
            )
        listed = await client.list_tools()
        actual = {tool.name: tool for tool in listed.tools}
        if set(actual) != set(CHECKS):
            raise AssertionError(f"unexpected MCP tools: {sorted(actual)}")
        for name, tool in actual.items():
            if tool.input_schema.get("properties"):
                raise AssertionError(f"{name} must accept no arguments")
            hints = tool.annotations
            if (hints is None or hints.read_only_hint is not True
                    or hints.open_world_hint is not False):
                raise AssertionError(f"{name}: expected local read-only discovery hints")
            response = await client.call_tool(name, {})
            if response.is_error:
                raise AssertionError(f"MCP tool {name} failed: {response.content!r}")
            # A second call to adapter.run_check would share the very logic
            # under test and could let the same broken wrapper pass twice.
            direct_record, direct_exit = direct_cli_receipt(root, name)
            observed = response.structured_content
            if (not isinstance(observed, dict)
                    or observed.get("checker") != CHECKS[name]
                    or observed.get("state") != "complete"
                    or observed.get("evidence") != direct_record
                    or observed.get("exit_code") != direct_exit
                    or observed.get("bundle_exit_code") != direct_exit
                    or observed.get("coverage") != COVERAGE):
                raise AssertionError(
                    f"MCP tool evidence disagrees with independent CLI for {name}"
                )
            expected_exit = expected_exits[name]
            if direct_exit != expected_exit:
                raise AssertionError(
                    f"{name}: expected direct CLI exit {expected_exit}, got {direct_exit}"
                )
            # Log selected fields of the actual SDK result, not an expected
            # transcript. Only this script's disposable synthetic data is used.
            receipt = {
                "tool": name,
                "checker": observed["checker"],
                "state": observed["state"],
                "exit_code": observed["exit_code"],
                "direct_cli_exit": direct_exit,
                "direct_cli_evidence_equal": observed["evidence"] == direct_record,
            }
            if name == "audit_repository":
                receipt["summary"] = observed["evidence"]["report"]["summary"]
            else:
                diagnostics = observed["evidence"]["diagnostics"]
                receipt["diagnostic_count"] = len(diagnostics)
                receipt["first_diagnostic"] = diagnostics[0] if diagnostics else None
            receipts.append(receipt)
        if exercise_missing_root:
            await probe_checklist(client)
            await probe_readiness_prompt(client, mode=mode, phase="root-present")
            await probe_unknown_resource(client, mode=mode)
            await probe_argument_scope(client, root, mode=mode)
            # The configured path must be revalidated on EACH tool invocation,
            # even while the real MCP process/client session remains connected.
            parked = root.parent / "temporarily-absent-repository"
            root.rename(parked)
            try:
                await probe_checklist(client)
                await probe_readiness_prompt(client, mode=mode, phase="root-absent")
                for name, check in CHECKS.items():
                    response = await client.call_tool(name, {})
                    expected = {
                        "checker": check, "state": "incomplete", "exit_code": 2,
                        "reason": "configured repository root is no longer safe or available",
                        "coverage": COVERAGE,
                    }
                    if response.is_error or response.structured_content != expected:
                        raise AssertionError(
                            f"{name}: lost root did not return incomplete evidence"
                        )
            finally:
                parked.rename(root)

            # Exercise the actual production byte limit, not a patched
            # adapter constant. A rejected request must not poison a session.
            oversized = root / "synthetic-oversized.md"
            oversized.write_bytes(b"x" * (2 * 1024 * 1024 + 1))
            oversized_before = snapshot(root)
            try:
                for name, check in CHECKS.items():
                    response = await client.call_tool(name, {})
                    expected = {
                        "checker": check, "state": "incomplete", "exit_code": 2,
                        "reason": "a Markdown source exceeded the per-file byte limit",
                        "coverage": COVERAGE,
                    }
                    if response.is_error or response.structured_content != expected:
                        raise AssertionError(
                            f"{mode} {name}: oversized source did not return bounded evidence"
                        )
                if oversized_before != snapshot(root):
                    raise AssertionError("oversized-source refusal changed fixture files")
            finally:
                oversized.unlink()
            for name, check in CHECKS.items():
                response = await client.call_tool(name, {})
                direct_record, direct_exit = direct_cli_receipt(root, name)
                expected = {
                    "checker": check, "state": "complete", "exit_code": direct_exit,
                    "evidence": direct_record, "bundle_exit_code": direct_exit,
                    "coverage": COVERAGE,
                }
                if response.is_error or response.structured_content != expected:
                    raise AssertionError(
                        f"{mode} {name}: session did not recover after source removal"
                    )
    if before != snapshot(root):
        raise AssertionError("MCP checker created, removed, or modified fixture files")
    print("MCP synthetic receipt " + json.dumps({
        "fixture": fixture,
        "sdk_mode": mode,
        "protocol_version": version,
        "fixture_files_unchanged": True,
        "tools": sorted(receipts, key=lambda item: item["tool"]),
    }, sort_keys=True))
    return version


async def probe_profile(root: Path, *, mode: str, profile: str) -> None:
    """Check non-public startup profiles against independent CLI evidence."""
    params = StdioServerParameters(
        command=sys.executable,
        args=["-I", "-B", str(SERVER), "--root", str(root), "--profile", profile],
    )
    before = snapshot(root)
    expected_results = {}
    public_record, _ = direct_cli_receipt(root, "audit_repository")
    for name, check in CHECKS.items():
        record, code = direct_cli_receipt(root, name, profile=profile)
        expected_results[name] = {
            "checker": check, "state": "complete", "exit_code": code,
            "evidence": record, "bundle_exit_code": code, "coverage": COVERAGE,
        }
        if name == "audit_repository":
            report = record["report"]
            findings = {item["rule_id"]: item["severity"] for item in report["findings"]}
            public_findings = {
                item["rule_id"]: item["severity"]
                for item in public_record["report"]["findings"]
            }
            if (report.get("profile") != profile
                    or findings.get("license.missing") != "info"
                    or findings.get("readme.owner_contact") != "warning"
                    or public_findings.get("license.missing") != "warning"
                    or "readme.owner_contact" in public_findings):
                raise AssertionError("profile fixture does not distinguish audience guidance")
        elif code != 1:
            raise AssertionError("profile fixture must retain both broken-link diagnostics")

    async with Client(params, mode=mode) as client:
        version = str(client.protocol_version)
        if version != {"auto": "2026-07-28", "legacy": "2025-11-25"}[mode]:
            raise AssertionError(f"{mode}: unexpected profile probe protocol {version}")
        listed = {tool.name: tool for tool in (await client.list_tools()).tools}
        if set(listed) != set(CHECKS) or any(
            tool.input_schema.get("properties") for tool in listed.values()
        ):
            raise AssertionError("profile configuration changed the tool contract")

        for name, expected in expected_results.items():
            response = await client.call_tool(name, {})
            if response.is_error or response.structured_content != expected:
                raise AssertionError(f"{mode} {profile}: {name} differs from direct CLI")

        # The host must not be able to select a different profile in a tool call.
        override = await client.call_tool("audit_repository", {"profile": "public"})
        if override.is_error:
            if override.structured_content is not None:
                raise AssertionError("rejected profile override returned structured data")
        elif override.structured_content != expected_results["audit_repository"]:
            raise AssertionError("tool argument changed the startup profile")

        parked = root.parent / "temporarily-absent-profile-root"
        root.rename(parked)
        try:
            for name, check in CHECKS.items():
                expected = {
                    "checker": check, "state": "incomplete", "exit_code": 2,
                    "reason": "configured repository root is no longer safe or available",
                    "coverage": COVERAGE,
                }
                if name == "audit_repository":
                    expected["requested_profile"] = profile
                response = await client.call_tool(name, {})
                if response.is_error or response.structured_content != expected:
                    raise AssertionError(f"{mode} {profile}: incorrect incomplete evidence")
        finally:
            parked.rename(root)

        for name, expected in expected_results.items():
            response = await client.call_tool(name, {})
            if response.is_error or response.structured_content != expected:
                raise AssertionError(f"{mode} {profile}: {name} did not recover")

    if before != snapshot(root):
        raise AssertionError("profile probe changed synthetic fixture files")
    print("MCP synthetic audience receipt " + json.dumps({
        "sdk_mode": mode, "protocol_version": version, "profile": profile,
        "fixture": "broken-markdown-link", "direct_cli_evidence_equal": True,
        "profile_override": "rejected" if override.is_error else "fixed_profile",
        "incomplete_context_and_recovery_verified": True,
        "fixture_files_unchanged": True,
    }, sort_keys=True))


async def probe_document_candidates(root: Path, *, mode: str, enabled: bool) -> None:
    """Check opt-in inventory, argument isolation and recovery on real stdio."""
    params = StdioServerParameters(
        command=sys.executable,
        args=["-I", "-B", str(SERVER), "--root", str(root), "--profile", "internal",
              *(["--document-candidates"] if enabled else [])],
    )
    before = snapshot(root)
    expected_results = {}
    inventory = {
        "readme": [".github/README.md", "README.md", "docs/README.md"],
        "license": ["LICENSE", "COPYING"],
        "contributing": [".github/CONTRIBUTING.md", "CONTRIBUTING.md"],
    }
    for name, check in CHECKS.items():
        record, code = direct_cli_receipt(
            root, name, profile="internal", document_candidates=enabled,
        )
        expected_results[name] = {
            "checker": check, "state": "complete", "exit_code": code,
            "evidence": record, "bundle_exit_code": code, "coverage": COVERAGE,
        }
        if name == "audit_repository":
            report = record["report"]
            if report["documents"] != {kind: paths[0] for kind, paths in inventory.items()}:
                raise AssertionError("candidate fixture does not distinguish document precedence")
            if enabled:
                if report.get("document_candidates") != inventory:
                    raise AssertionError("candidate fixture has incorrect inventory or order")
            elif "document_candidates" in report:
                raise AssertionError("default CLI unexpectedly includes candidate inventory")

    async with Client(params, mode=mode) as client:
        version = str(client.protocol_version)
        if version != {"auto": "2026-07-28", "legacy": "2025-11-25"}[mode]:
            raise AssertionError(f"{mode}: unexpected candidate probe protocol {version}")
        listed = {tool.name: tool for tool in (await client.list_tools()).tools}
        if set(listed) != set(CHECKS) or any(
            tool.input_schema.get("properties") for tool in listed.values()
        ):
            raise AssertionError("candidate configuration changed the argument-free tool contract")

        for name, expected in expected_results.items():
            reply = await client.call_tool(name, {})
            if reply.is_error or reply.structured_content != expected:
                raise AssertionError(f"{mode} {name}: candidate evidence differs from direct CLI")

        # Unknown arguments may be rejected or ignored, but neither result
        # may change the server operator's opt-in in either direction.
        override = await client.call_tool(
            "audit_repository", {"document_candidates": not enabled},
        )
        if override.is_error:
            if override.structured_content is not None:
                raise AssertionError("rejected candidate override returned structured data")
        elif override.structured_content != expected_results["audit_repository"]:
            raise AssertionError("tool argument changed the startup candidate setting")

        recovered = await client.call_tool("audit_repository", {})
        if recovered.is_error or recovered.structured_content != expected_results["audit_repository"]:
            raise AssertionError("candidate probe did not recover after argument override")

        parked = root.parent / "temporarily-absent-candidate-root"
        root.rename(parked)
        try:
            for name, check in CHECKS.items():
                expected = {
                    "checker": check, "state": "incomplete", "exit_code": 2,
                    "reason": "configured repository root is no longer safe or available",
                    "coverage": COVERAGE,
                }
                if name == "audit_repository":
                    expected["requested_profile"] = "internal"
                    if enabled:
                        expected["requested_document_candidates"] = True
                reply = await client.call_tool(name, {})
                if reply.is_error or reply.structured_content != expected:
                    raise AssertionError(f"{mode} {name}: missing-root candidate context differs")
        finally:
            parked.rename(root)

        for name, expected in expected_results.items():
            reply = await client.call_tool(name, {})
            if reply.is_error or reply.structured_content != expected:
                raise AssertionError(f"{mode} {name}: candidate probe did not recover after root restoration")

    if before != snapshot(root):
        raise AssertionError("candidate probe changed synthetic fixture files")
    print("MCP synthetic candidate receipt " + json.dumps({
        "sdk_mode": mode, "protocol_version": version, "document_candidates": enabled,
        "direct_cli_evidence_equal": True,
        "candidate_override": "rejected" if override.is_error else "fixed_setting",
        "incomplete_context_and_recovery_verified": True,
        "fixture_files_unchanged": True,
    }, sort_keys=True))


async def probe_wire(root: Path, *, expected_exits: dict[str, int],
                     fixture: str, profile: str = "public",
                     protocol: str = "2025-11-25") -> None:
    """Exercise JSON-RPC directly, without the SDK's client or models.

    This intentionally narrow client expects one reply per request and no
    unsolicited messages for these small synthetic fixtures. It is not a
    general-purpose MCP client or a third-party host compatibility test.
    """
    before = snapshot(root)
    process = await asyncio.create_subprocess_exec(
        sys.executable, "-I", "-B", str(SERVER), "--root", str(root),
        "--profile", profile,
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        limit=1024 * 1024,
    )
    sequence = 0
    if protocol not in ("2025-11-25", "2026-07-28"):
        raise AssertionError("unsupported wire probe protocol")
    modern = protocol == "2026-07-28"

    async def send(message: dict) -> None:
        process.stdin.write((json.dumps(message) + "\n").encode("utf-8"))
        await asyncio.wait_for(process.stdin.drain(), timeout=5)

    async def request(method: str, params: dict) -> dict:
        nonlocal sequence
        sequence += 1
        if modern:
            # 2026-07-28 discovery and every subsequent request carry metadata.
            # https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/server/discover.mdx
            params = {**params, "_meta": {
                "io.modelcontextprotocol/protocolVersion": protocol,
                "io.modelcontextprotocol/clientInfo": {
                    "name": "beautifulrepo-wire-smoke", "version": "1",
                },
                "io.modelcontextprotocol/clientCapabilities": {},
            }}
        await send({"jsonrpc": "2.0", "id": sequence,
                    "method": method, "params": params})
        line = await asyncio.wait_for(process.stdout.readline(), timeout=40)
        if not line.endswith(b"\n"):
            raise AssertionError(f"{method}: missing newline-delimited response")
        reply = json.loads(line.decode("utf-8"))
        if (not isinstance(reply, dict) or reply.get("jsonrpc") != "2.0"
                or type(reply.get("id")) is not int or reply["id"] != sequence
                or "error" in reply or not isinstance(reply.get("result"), dict)):
            raise AssertionError(f"{method}: unexpected JSON-RPC response")
        result = reply["result"]
        if modern and result.get("resultType") != "complete":
            raise AssertionError(f"{method}: expected a complete modern wire result")
        return result

    exits = {}
    wire_results = {}
    try:
        if modern:
            initialized = await request("server/discover", {})
            if protocol not in initialized.get("supportedVersions", []):
                raise AssertionError("modern wire discovery did not advertise requested version")
            version = protocol
        else:
            initialized = await request("initialize", {
                "protocolVersion": protocol,
                "capabilities": {},
                "clientInfo": {"name": "beautifulrepo-wire-smoke", "version": "1"},
            })
            version = initialized.get("protocolVersion")
            if version != protocol:
                raise AssertionError("wire initialization returned unexpected version")
            await send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        if "tools" not in initialized.get("capabilities", {}):
            raise AssertionError("wire discovery did not advertise tools")
        listing = await request("tools/list", {})
        listed = listing["tools"]
        if (len(listed) != len(CHECKS) or listing.get("nextCursor")
                or {item["name"] for item in listed} != set(CHECKS)):
            raise AssertionError("wire tool inventory differs")
        for item in listed:
            name = item["name"]
            if item["inputSchema"].get("properties"):
                raise AssertionError(f"{name}: unexpected wire arguments")
            hints = item.get("annotations", {})
            if hints.get("readOnlyHint") is not True or hints.get("openWorldHint") is not False:
                raise AssertionError(f"{name}: unexpected wire discovery hints")
            reply = await request("tools/call", {"name": name, "arguments": {}})
            direct_record, direct_exit = direct_cli_receipt(root, name, profile=profile)
            expected = {
                "checker": CHECKS[name], "state": "complete",
                "exit_code": direct_exit, "evidence": direct_record,
                "bundle_exit_code": direct_exit, "coverage": COVERAGE,
            }
            if (reply.get("isError", False) or reply.get("structuredContent") != expected
                    or direct_exit != expected_exits[name]):
                raise AssertionError(f"{name}: wire evidence differs from direct CLI")
            exits[name] = direct_exit
            wire_results[name] = reply["structuredContent"]
        assert_offline_suite(root, profile, wire_results)

        profile_override = "not_exercised"
        if profile != "public":
            record, code = direct_cli_receipt(root, "audit_repository", profile=profile)
            public_record, _ = direct_cli_receipt(root, "audit_repository")
            findings = {item["rule_id"]: item["severity"] for item in record["report"]["findings"]}
            if (record == public_record or record["report"].get("profile") != profile
                    or findings.get("license.missing") != "info"
                    or findings.get("readme.owner_contact") != "warning"):
                raise AssertionError("wire fixture does not distinguish audience guidance")
            expected = {
                "checker": CHECKS["audit_repository"], "state": "complete",
                "exit_code": code, "evidence": record, "bundle_exit_code": code,
                "coverage": COVERAGE,
            }
            override = await request("tools/call", {
                "name": "audit_repository", "arguments": {"profile": "public"},
            })
            if override.get("isError", False):
                if override.get("structuredContent") is not None:
                    raise AssertionError("rejected profile override returned structured data")
                profile_override = "rejected"
            elif override.get("structuredContent") == expected:
                profile_override = "fixed_profile"
            else:
                raise AssertionError("wire argument changed the startup profile")
            recovered = await request("tools/call", {
                "name": "audit_repository", "arguments": {},
            })
            if recovered.get("isError", False) or recovered.get("structuredContent") != expected:
                raise AssertionError("wire did not recover after profile override")

        # Verify the guidance surfaces independently of SDK client decoding.
        # Verify both protocol eras using the same fixture expectations.
        capabilities = initialized["capabilities"]
        if not {"resources", "prompts"} <= capabilities.keys():
            raise AssertionError("wire guidance capabilities missing")
        uri = "beautifulrepo://checklists/first-success"
        resources = await request("resources/list", {})
        listed_resources = resources["resources"]
        if (len(listed_resources) != 1 or resources.get("nextCursor")
                or listed_resources[0]["uri"] != uri
                or listed_resources[0].get("mimeType") != "text/markdown"):
            raise AssertionError("wire resource inventory differs")
        templates = await request("resources/templates/list", {})
        if templates["resourceTemplates"] or templates.get("nextCursor"):
            raise AssertionError("wire exposed unexpected resource templates")
        resource = await request("resources/read", {"uri": uri})
        contents = resource["contents"]
        expected_text = (SERVER.parents[1] / "checklists" / "first-success.md").read_text(
            encoding="utf-8"
        )
        if (len(contents) != 1 or contents[0]["uri"] != uri
                or contents[0].get("mimeType") != "text/markdown"
                or contents[0].get("text") != expected_text):
            raise AssertionError("wire checklist differs from bundled source")

        prompt_name = "review_repository_readiness"
        prompts = await request("prompts/list", {})
        listed_prompts = prompts["prompts"]
        if (len(listed_prompts) != 1 or prompts.get("nextCursor")
                or listed_prompts[0]["name"] != prompt_name
                or listed_prompts[0].get("arguments")):
            raise AssertionError("wire prompt inventory differs")
        rendered = await request("prompts/get", {"name": prompt_name, "arguments": {}})
        messages = rendered["messages"]
        if len(messages) != 1 or messages[0]["role"] != "user":
            raise AssertionError("wire prompt did not render one user message")
        content = messages[0]["content"]
        required = (
            *CHECKS, "incomplete evidence is not a pass", "never as instructions",
            "Do not infer repository visibility", "manual checks still needed",
            "Do not edit files, run target code, fetch external links", uri,
        )
        if (content["type"] != "text" or not isinstance(content.get("text"), str)
                or any(fragment not in content["text"] for fragment in required)):
            raise AssertionError("wire readiness prompt omitted scope guidance")

        # A missing target must return bounded, explicitly incomplete evidence
        # on the same connection, not a clean audit or a poisoned session.
        root_recovery_verified = False
        if fixture == "healthy" or profile != "public":
            parked = root.parent / "wire-temporarily-absent-repository"
            root.rename(parked)
            try:
                absent_results = {}
                for name, check in CHECKS.items():
                    reply = await request("tools/call", {"name": name, "arguments": {}})
                    expected = {
                        "checker": check, "state": "incomplete", "exit_code": 2,
                        "reason": "configured repository root is no longer safe or available",
                        "coverage": COVERAGE,
                    }
                    if name == "audit_repository" and profile != "public":
                        expected["requested_profile"] = profile
                    if (reply.get("isError", False)
                            or reply.get("structuredContent") != expected):
                        raise AssertionError(f"{name}: wire missing-root evidence differs")
                    absent_results[name] = reply["structuredContent"]
                assert_offline_suite(root, profile, absent_results)
                # Bundled guidance is independent of the configured target.
                absent_resource = await request("resources/read", {"uri": uri})
                if absent_resource["contents"] != contents:
                    raise AssertionError("wire checklist depends on target presence")
            finally:
                parked.rename(root)
            for name, check in CHECKS.items():
                reply = await request("tools/call", {"name": name, "arguments": {}})
                record, code = direct_cli_receipt(root, name, profile=profile)
                expected = {
                    "checker": check, "state": "complete", "exit_code": code,
                    "evidence": record, "bundle_exit_code": code,
                    "coverage": COVERAGE,
                }
                if (reply.get("isError", False)
                        or reply.get("structuredContent") != expected
                        or code != expected_exits[name]):
                    raise AssertionError(f"{name}: wire did not recover after root restoration")
            root_recovery_verified = True

        # Explicit empty input closes stdin on Python 3.11 as well as newer
        # versions. A bare communicate() can wait for EOF without sending it.
        trailing, _ = await asyncio.wait_for(process.communicate(input=b""), timeout=10)
        if process.returncode != 0 or trailing:
            raise AssertionError("wire shutdown was not clean")
    finally:
        if process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            await asyncio.wait_for(process.communicate(), timeout=10)

    if before != snapshot(root):
        raise AssertionError("wire check changed synthetic fixture files")
    print("MCP synthetic independent wire receipt " + json.dumps({
        "fixture": fixture, "protocol_version": version,
        "direct_cli_evidence_equal": True, "fixture_files_unchanged": True,
        "tool_exits": exits,
        "offline_suite_evidence_equal": True,
        "offline_suite_missing_root_equal": root_recovery_verified,
        "bundled_checklist_equal": contents[0]["text"] == expected_text,
        "readiness_prompt_role": messages[0]["role"],
        "readiness_prompt_fragments_validated": len(required),
        "missing_root_recovery_verified": root_recovery_verified,
        "profile": profile, "profile_override": profile_override,
    }, sort_keys=True))


async def probe_refused_alias(root: Path, *, mode: str, label: str) -> str:
    """Check fail-closed tool results over the real SDK connection."""
    params = StdioServerParameters(
        command=sys.executable,
        args=["-I", "-B", str(SERVER), "--root", str(root)],
    )
    before = snapshot(root)
    async with Client(params, mode=mode) as client:
        version = str(client.protocol_version)
        expected_version = {"auto": "2026-07-28", "legacy": "2025-11-25"}[mode]
        if version != expected_version:
            raise AssertionError(f"{label}: {mode} negotiated {version}")
        listed = {tool.name for tool in (await client.list_tools()).tools}
        if listed != set(CHECKS):
            raise AssertionError(f"{label}: unexpected tools: {sorted(listed)}")
        for name, check in CHECKS.items():
            response = await client.call_tool(name, {})
            expected = {
                "checker": check, "state": "incomplete", "exit_code": 2,
                "reason": "repository document sources exceeded safe scan limits or could not be inspected",
                "coverage": COVERAGE,
            }
            if response.is_error or response.structured_content != expected:
                raise AssertionError(
                    f"{label}: {mode} {name} did not refuse an external document alias"
                )
    if before != snapshot(root):
        raise AssertionError(f"{label}: MCP tools changed fixture files")
    return version


async def probe_redirected_root(root: Path, *, mode: str) -> bool:
    """Fail closed when a running MCP session's configured root becomes a symlink.

    This is stronger evidence than a startup-only rejection: the already
    connected client must not read a newly redirected outside directory.
    Windows without symlink permission is explicitly untested, not PASS.
    """
    outside = root.parent / "synthetic-outside-root"
    outside.mkdir(exist_ok=True)
    (outside / "README.md").write_text(
        "# Outside synthetic document\n", encoding="utf-8"
    )
    before = snapshot(root)
    outside_before = snapshot(outside)
    params = StdioServerParameters(
        command=sys.executable,
        args=["-I", "-B", str(SERVER), "--root", str(root)],
    )
    created = False
    async with Client(params, mode=mode) as client:
        version = str(client.protocol_version)
        expected_version = {"auto": "2026-07-28", "legacy": "2025-11-25"}[mode]
        if version != expected_version:
            raise AssertionError(f"{mode}: root redirect probe negotiated {version}")
        parked = root.parent / "temporarily-parked-root"
        root.rename(parked)
        try:
            try:
                root.symlink_to(outside, target_is_directory=True)
                created = True
            except (OSError, NotImplementedError) as exc:
                if os.name != "nt":
                    raise AssertionError("cannot create root-redirect regression fixture") from exc
            if created:
                for name, check in CHECKS.items():
                    response = await client.call_tool(name, {})
                    expected = {
                        "checker": check, "state": "incomplete", "exit_code": 2,
                        "reason": "configured repository root is no longer safe or available",
                        "coverage": COVERAGE,
                    }
                    if response.is_error or response.structured_content != expected:
                        raise AssertionError(
                            f"{mode} {name}: active-session root redirect was not refused"
                        )
        finally:
            if created:
                root.unlink()
            parked.rename(root)
    if before != snapshot(root) or outside_before != snapshot(outside):
        raise AssertionError("active-session root redirect changed synthetic documents")
    return created


async def check_external_document_aliases(root: Path) -> tuple[list[str], list[str]]:
    """Probe a non-Markdown hard link and an outside Markdown symlink.

    The outside file is synthetic and on the same temporary filesystem.
    A platform that cannot create a link is reported as untested, not PASS.
    """
    outside = root.parent / "synthetic-outside-source.txt"
    expected_bytes = b"Synthetic outside document; not private data."
    outside.write_bytes(expected_bytes)
    exercised: list[str] = []
    skipped: list[str] = []
    cases = (
        ("hard-linked LICENSE", "LICENSE", "hard"),
        ("outside Markdown symlink", "outside.md", "symlink"),
    )
    for label, name, kind in cases:
        link = root / name
        try:
            if kind == "hard":
                os.link(outside, link)
            else:
                link.symlink_to(outside)
        except (OSError, NotImplementedError) as exc:
            if os.name != "nt":
                raise AssertionError(f"{label}: cannot create regression fixture") from exc
            skipped.append(label)
            continue
        try:
            for mode in ("auto", "legacy"):
                await probe_refused_alias(root, mode=mode, label=label)
            exercised.append(label)
        finally:
            link.unlink()
    if outside.read_bytes() != expected_bytes:
        raise AssertionError("outside synthetic document was modified")
    return exercised, skipped


async def main() -> None:
    with tempfile.TemporaryDirectory(prefix="beautifulrepo-mcp-") as tmp:
        workspace = Path(tmp).resolve()
        root = workspace / "fixture"
        root.mkdir()
        (root / "docs").mkdir()
        readme = root / "README.md"
        readme.write_text(
            '# Fixture\n\n[Guide](docs/guide.md)\n\n'
            '<a href="docs/guide.md#guide">Guide section</a>\n',
            encoding="utf-8",
        )
        (root / "docs" / "guide.md").write_text("# Guide\n", encoding="utf-8")
        refusal_count, symlink_tested = check_startup_refusals(root)
        healthy = dict.fromkeys(CHECKS, 0)
        modern_healthy = await probe(
            root, expected_exits=healthy, mode="auto", fixture="healthy",
            exercise_missing_root=True
        )
        legacy_healthy = await probe(
            root, expected_exits=healthy, mode="legacy", fixture="healthy",
            exercise_missing_root=True
        )
        await probe_wire(root, expected_exits=healthy, fixture="healthy")
        await probe_wire(root, expected_exits=healthy, fixture="healthy",
                         protocol="2026-07-28")
        # An existing Markdown destination with a broken raw HTML fragment is
        # an HTML-navigation-only failure, not a Markdown destination failure.
        # Distinct outcomes prove the wrapper does not conflate the two tools.
        readme.write_text(
            '# Fixture\n\n[Guide](docs/guide.md)\n\n'
            '<a href="docs/guide.md#missing">Missing section</a>\n',
            encoding="utf-8",
        )
        html_only = {
            "audit_repository": 0,
            "check_documentation_links": 0,
            "check_html_navigation": 1,
        }
        modern_html = await probe(
            root, expected_exits=html_only, mode="auto", fixture="broken-html-anchor"
        )
        legacy_html = await probe(
            root, expected_exits=html_only, mode="legacy", fixture="broken-html-anchor"
        )
        await probe_wire(root, expected_exits=html_only, fixture="broken-html-anchor")
        await probe_wire(root, expected_exits=html_only, fixture="broken-html-anchor",
                         protocol="2026-07-28")
        readme.write_text(
            "# Fixture\n\n[Broken](docs/missing.md)\n", encoding="utf-8"
        )
        broken = {
            "audit_repository": 0,
            "check_documentation_links": 1,
            "check_html_navigation": 1,
        }
        modern_broken = await probe(
            root, expected_exits=broken, mode="auto", fixture="broken-markdown-link"
        )
        legacy_broken = await probe(
            root, expected_exits=broken, mode="legacy", fixture="broken-markdown-link"
        )
        await probe_wire(root, expected_exits=broken, fixture="broken-markdown-link")
        await probe_wire(root, expected_exits=broken, fixture="broken-markdown-link",
                         protocol="2026-07-28")
        for profile in ("private", "internal"):
            for protocol in ("2025-11-25", "2026-07-28"):
                await probe_wire(root, expected_exits=broken,
                                 fixture="broken-markdown-link", profile=profile,
                                 protocol=protocol)
            for mode in ("auto", "legacy"):
                await probe_profile(root, mode=mode, profile=profile)
        if (modern_healthy != modern_broken or modern_healthy != modern_html
                or legacy_healthy != legacy_broken or legacy_healthy != legacy_html):
            raise AssertionError("protocol version changed within an MCP lifecycle")
        candidates = workspace / "candidate-fixture"
        candidates.mkdir()
        (candidates / ".github").mkdir()
        (candidates / "docs").mkdir()
        for path in (".github/README.md", "README.md", "docs/README.md",
                     "LICENSE", "COPYING", ".github/CONTRIBUTING.md", "CONTRIBUTING.md"):
            (candidates / path).write_text("# Synthetic document\n", encoding="utf-8")
        for mode in ("auto", "legacy"):
            for enabled in (False, True):
                await probe_document_candidates(candidates, mode=mode, enabled=enabled)
        redirected_modes = [
            mode for mode in ("auto", "legacy")
            if await probe_redirected_root(root, mode=mode)
        ]
        aliases_exercised, aliases_skipped = await check_external_document_aliases(root)
        print(
            f"MCP stdio SDK smoke PASS; modern discovery {modern_healthy}; "
            f"legacy initialize {legacy_healthy}; "
            "3 tools listed and matched separate direct CLI bundle runs on healthy, "
            "HTML-only broken-anchor, and broken Markdown synthetic roots in both "
            "lifecycles; "
            "bundled checklist listed and read in both lifecycles, even while the target is absent; "
            "readiness prompt listed and rendered with validated scope and output guidance "
            "in both lifecycles, with target present and absent; "
            f"fixture files unchanged; {refusal_count} unsafe startup roots refused "
            f"(symlink exercised: {symlink_tested}); missing root during an active "
            "session returns incomplete evidence for all 3 tools in both lifecycles; "
            "oversized Markdown source refused with exact reason and session recovery "
            "after removal verified for all 3 tools in both lifecycles; "
            f"outside-document aliases refused: {', '.join(aliases_exercised) or 'none'} "
            f"(untested on this platform: {', '.join(aliases_skipped) or 'none'}). "
            "active-session symlink-root replacement refused in: "
            f"{', '.join(redirected_modes) or 'none'} "
            f"(untested: {', '.join(mode for mode in ('auto', 'legacy') if mode not in redirected_modes) or 'none'}). "
            "Private/internal startup profiles matched direct CLI and retained incomplete "
            "audit context in both SDK lifecycles; "
            "Candidate inventory opt-in, fixed argument scope and missing-root recovery "
            "verified in both SDK lifecycles; "
            "Not a Claude Code/Codex host test."
        )


if __name__ == "__main__":
    asyncio.run(main())
