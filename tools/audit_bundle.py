#!/usr/bin/env python3
"""Combine BeautifulRepo's three offline checkers without running target code.

This is a local source checker, not a renderer, MCP server, or sandbox against
concurrent filesystem changes. No processes or network clients are launched.
"""
from __future__ import annotations

import argparse
from html import escape
import importlib.util
import json
from pathlib import Path
import stat
import sys

RESULT_LIMIT = 128 * 1024
JUNCTION_TAG = getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", 0xA0000003)
CHECKERS = ("entry_points", "markdown_links", "html_navigation")
PROFILES = ("public", "internal", "private")
MODULES = {
    "entry_points": "repo_audit",
    "markdown_links": "docs_links",
    "html_navigation": "html_navigation",
}


def checked_root(value: str) -> Path:
    """Reject redirects anywhere in the requested root's lexical ancestry.

    A real directory beneath a symlinked parent is still a redirected target.
    Inspect components (including those before '..') before resolving. This is
    preflight only, not protection against concurrent filesystem replacement.
    """
    path = Path(value).absolute()
    try:
        for component in reversed((path, *path.parents)):
            info = component.lstat()
            if (stat.S_ISLNK(info.st_mode)
                    or getattr(info, "st_reparse_tag", 0) == JUNCTION_TAG
                    or (getattr(info, "st_file_attributes", 0)
                        & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))
                    or getattr(component, "is_junction", lambda: False)()):
                raise ValueError(
                    "root must be an ordinary directory without redirected ancestors"
                )
        if not stat.S_ISDIR(path.lstat().st_mode):
            raise ValueError("root must be an ordinary directory")
        return path.resolve(strict=True)
    except (OSError, RuntimeError, ValueError) as exc:
        if isinstance(exc, ValueError) and str(exc).startswith("root must be"):
            raise
        raise ValueError("root must be an existing readable directory") from None


def load_checker(name: str):
    """Load only a checked-in sibling module, never a module from the target."""
    path = Path(__file__).resolve().with_name(MODULES[name] + ".py")
    existing = sys.modules.get(MODULES[name])
    if existing is not None and Path(getattr(existing, "__file__", "")).resolve() == path:
        return existing
    spec = importlib.util.spec_from_file_location(MODULES[name], path)
    if spec is None or spec.loader is None:
        raise RuntimeError("checked-in checker module is unavailable")
    module = importlib.util.module_from_spec(spec)
    sys.modules[MODULES[name]] = module
    # Isolated (-I) execution still writes __pycache__ for dynamically loaded
    # sibling modules. An audit of this checkout must not modify it.
    prior_bytecode = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(MODULES[name], None)
        raise
    finally:
        sys.dont_write_bytecode = prior_bytecode
    return module


def check_once(name: str, root: Path, *, exclude: tuple[str, ...] = (),
               profile: str = "public", document_candidates: bool = False) -> dict:
    module = load_checker(name)
    if name == "entry_points":
        report = module.audit_repository(root, profile=profile,
                                         document_candidates=document_candidates)
        return {"state": "complete", "exit_code": 0, "report": report}
    # Inventory omissions and failed reads are not ordinary findings. The
    # standalone checkers retain detailed diagnostics; the bundle uses its
    # existing path-free incomplete-result contract (also consumed by MCP).
    errors, destinations, files = module.check_repo(
        root, exclude, require_complete_inventory=True, require_complete_reads=True)
    return {
        "state": "complete", "exit_code": 1 if errors else 0,
        "diagnostics": errors,
        "checked_destinations": destinations,
        "inspected_markdown_files": files,
    }


def bounded(record: dict) -> dict:
    """Over-limit evidence is incomplete, never a truncated success."""
    if len(json.dumps(record, ensure_ascii=True).encode("utf-8")) > RESULT_LIMIT:
        return {"state": "incomplete", "exit_code": None,
                "reason": "checker result exceeded the 128-KiB limit"}
    return record


def run_bundle(root: Path, *, fail_on: str = "error",
               exclude: tuple[str, ...] = (), only: str | None = None,
               profile: str = "public", document_candidates: bool = False) -> tuple[dict, int]:
    if only is not None and only not in CHECKERS:
        raise ValueError("unknown checker")
    if profile not in PROFILES:
        raise ValueError("unknown audit profile")
    if profile != "public" and only not in (None, "entry_points"):
        raise ValueError("non-public profiles require the entry-point checker")
    if document_candidates and only not in (None, "entry_points"):
        raise ValueError("document candidates require the entry-point checker")
    names = (only,) if only is not None else CHECKERS
    results: dict = {}
    incomplete = False
    failed = False
    for name in names:
        try:
            record = bounded(check_once(name, root, exclude=exclude, profile=profile,
                                        document_candidates=document_candidates))
            if record["state"] == "complete" and name == "entry_points":
                report = record["report"]
                if (not isinstance(report, dict) or report.get("schema_version") != 1
                        or report.get("profile", "public") != profile
                        or not isinstance(report.get("findings"), list)
                        or not isinstance(report.get("summary"), dict)
                        or any(type(report["summary"].get(level)) is not int
                               for level in ("error", "warning", "info"))):
                    raise ValueError("unexpected audit report")
        except Exception:
            # These are the project's trusted checkers; never leak exception paths
            # or turn unexpected failures into a successful scan.
            record = {"state": "incomplete", "exit_code": None,
                      "reason": "checker failed before producing complete evidence"}
        if record["state"] != "complete":
            # Keep requested audience context even without a native report.
            if name == "entry_points" and profile != "public":
                record = {**record, "requested_profile": profile}
            incomplete = True
        elif name == "entry_points":
            counts = record["report"]["summary"]
            if fail_on == "warning" and (counts["error"] or counts["warning"]):
                failed = True
            elif fail_on == "error" and counts["error"]:
                failed = True
        elif record["exit_code"] == 1:
            failed = True
        results[name] = record

    status = 2 if incomplete else 1 if failed else 0
    return {
        "schema_version": 1,
        "entry_point_threshold": fail_on if "entry_points" in names else None,
        "checks": results,
        "exit_code": status,
        "coverage": "Offline source-level inspection; not rendered, network, security or accessibility verification.",
    }, status


def _one_terminal_line(value: str) -> str:
    """Escape untrusted control/format characters in human-readable output."""
    return "".join(
        char if char.isprintable() else
        (f"\\u{ord(char):04x}" if ord(char) <= 0xFFFF
         else f"\\U{ord(char):08x}")
        for char in value
    )


def _document_coverage(report: dict) -> list[tuple[str, str, str | None]]:
    """Describe the three selected roles without equating selection with a read."""
    documents = report.get("documents")
    read_files = report.get("read_files")
    if not isinstance(documents, dict) or not isinstance(read_files, list):
        return []
    rows = []
    for role, label in (("readme", "README"), ("license", "License"),
                        ("contributing", "Contributing")):
        path = documents.get(role)
        status = ("not selected" if path is None else
                  "read" if path in read_files else "selected but unread")
        rows.append((label, status, path))
    return rows


def render_text(result: dict) -> str:
    lines = ["BeautifulRepo combined offline audit (no score)"]
    if result.get("entry_point_threshold") is not None:
        lines.append(f"Entry-point failure threshold: {result['entry_point_threshold']}")
    for name in CHECKERS:
        if name not in result["checks"]:
            continue
        item = result["checks"][name]
        lines.extend(("", f"{name}: {item['state']} (checker exit {item['exit_code']})"))
        if item["state"] != "complete":
            if "requested_profile" in item:
                lines.append(f"  Requested audit profile: {item['requested_profile']}")
            lines.append("  Incomplete: " + item["reason"])
        elif name == "entry_points":
            report = item["report"]
            if report.get("profile", "public") != "public":
                lines.append(f"  Audit profile: {report['profile']}")
            rows = _document_coverage(report)
            lines.append("  Document coverage (selected entry points):")
            if not rows:
                lines.append("    Unavailable")
            for label, status, path in rows:
                lines.append(f"    {label}: {status}" + (f" — {path}" if path is not None else ""))
            for finding in report["findings"]:
                loc = finding["path"] + (f":{finding['line']}" if finding["line"] else "")
                lines.append(f"  {finding['severity'].upper()} [{finding['rule_id']}] "
                             f"{loc}: {finding['message']}")
                lines.append("    Next: " + finding["remediation"])
            counts = report["summary"]
            lines.append(f"  Summary: {counts['error']} error(s), {counts['warning']} warning(s), "
                         f"{counts['info']} informational finding(s)")
        else:
            lines.append(f"  Checked {item['checked_destinations']} local destinations "
                         f"across {item['inspected_markdown_files']} Markdown files.")
            lines.extend("  " + diagnostic for diagnostic in item["diagnostics"])
    lines.extend(("", f"Exit {result['exit_code']}: 0=threshold clear, 1=findings, 2=incomplete."))
    lines.append(result["coverage"])
    return "\n".join(_one_terminal_line(line) for line in lines) + "\n"


def render_html(result: dict) -> str:
    """Render a standalone offline report, escaping all source diagnostics."""
    def safe(value: object) -> str:
        escaped = escape(_one_terminal_line(str(value)), quote=True)
        # ASCII output also works with narrow Windows terminal encodings.
        return escaped.encode("ascii", "xmlcharrefreplace").decode("ascii")

    status = {
        0: "Threshold clear (warnings may remain)",
        1: "Findings require attention",
        2: "Incomplete evidence; do not treat this as a pass",
    }[result["exit_code"]]
    parts = [
        "<!doctype html>",
        '<html lang="en"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>BeautifulRepo offline audit</title>",
        "<style>",
        ":root { color-scheme: light dark; font-family: system-ui, sans-serif; }",
        "body { max-width: 72ch; margin: 0 auto; padding: 1.25rem; line-height: 1.6; }",
        "section { border: 1px solid #8888; border-radius: .5rem; "
        "padding: 1rem; margin: 1rem 0; }",
        "code { overflow-wrap: anywhere; white-space: pre-wrap; }",
        "li { margin: .75rem 0; }",
        "</style></head><body><main>",
        "<h1>BeautifulRepo combined offline audit</h1>",
        "<p>Source-level evidence, not a repository quality score.</p>",
        f"<p><strong>Exit {result['exit_code']}: {safe(status)}</strong></p>",
    ]
    if result.get("entry_point_threshold") is not None:
        parts.append(f"<p>Entry-point failure threshold: {safe(result['entry_point_threshold'])}</p>")
    for name in CHECKERS:
        if name not in result["checks"]:
            continue
        item = result["checks"][name]
        parts.extend((
            f'<section aria-labelledby="{name}">',
            f'<h2 id="{name}">{safe(name.replace("_", " ").title())}</h2>',
            f"<p>Checker state: <strong>{safe(item['state'])}</strong></p>",
        ))
        if item["state"] != "complete":
            if "requested_profile" in item:
                parts.append(f"<p>Requested audit profile: {safe(item['requested_profile'])}</p>")
            parts.append(f"<p>Incomplete: {safe(item['reason'])}</p>")
        elif name == "entry_points":
            report = item["report"]
            counts = report["summary"]
            if report.get("profile", "public") != "public":
                parts.append(f"<p>Audit profile: {safe(report['profile'])}</p>")
            rows = _document_coverage(report)
            parts.append("<p>Document coverage (selected entry points):</p>")
            if rows:
                parts.append("<ul>")
                for label, status, path in rows:
                    location = " — <code>" + safe(path) + "</code>" if path is not None else ""
                    parts.append(f"<li>{label}: {status}{location}</li>")
                parts.append("</ul>")
            else:
                parts.append("<p>Unavailable</p>")
            parts.append(
                f"<p>{counts['error']} errors, {counts['warning']} warnings, "
                f"{counts['info']} informational findings.</p>"
            )
            if report["findings"]:
                parts.append("<ul>")
                for finding in report["findings"]:
                    location = str(finding["path"])
                    if finding["line"]:
                        location += f":{finding['line']}"
                    parts.append(
                        "<li><strong>" + safe(finding["severity"]).upper()
                        + " [" + safe(finding["rule_id"]) + "]</strong> "
                        + "<code>" + safe(location) + "</code>"
                        + "<p>" + safe(finding["message"]) + "</p>"
                        + "<p>Next: " + safe(finding["remediation"]) + "</p></li>"
                    )
                parts.append("</ul>")
            else:
                parts.append("<p>No entry-point findings reported.</p>")
        else:
            parts.append(
                f"<p>Checker exit {item['exit_code']}; "
                f"{item['checked_destinations']} local destinations across "
                f"{item['inspected_markdown_files']} Markdown files.</p>"
            )
            if item["diagnostics"]:
                parts.append("<ul>")
                parts.extend(
                    "<li><code>" + safe(line) + "</code></li>"
                    for line in item["diagnostics"]
                )
                parts.append("</ul>")
            else:
                parts.append("<p>No local-link diagnostics reported.</p>")
        parts.append("</section>")
    parts.extend((
        "<p>" + safe(result["coverage"]) + "</p>",
        "<p>Static local report with no scripts or remote assets. "
        "Paths and diagnostics may be sensitive; review before sharing. "
        "A browser view is not an accessibility certification.</p>",
        "</main></body></html>",
    ))
    return "\n".join(parts) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", help="stable local repository directory to inspect")
    parser.add_argument("--format", choices=("text", "json", "html"), default="text")
    parser.add_argument("--only", choices=CHECKERS,
                        help="run one checker rather than all three (default)")
    parser.add_argument("--fail-on", choices=("error", "warning", "never"), default="error",
                        help="entry-point threshold; local link errors always fail")
    parser.add_argument("--profile", choices=PROFILES, default="public",
                        help="entry-point audience; does not change local link checks")
    parser.add_argument("--document-candidates", action="store_true",
                        help="include ordered local entry-point candidate paths in JSON")
    parser.add_argument("--exclude", action="append", default=[], metavar="GLOB",
                        help="skip matching Markdown sources in both link checkers; "
                             "does not affect the entry-point audit")
    args = parser.parse_args(argv)
    if args.profile != "public" and args.only not in (None, "entry_points"):
        parser.error("non-public profiles require the entry-point checker")
    if args.document_candidates and args.format != "json":
        parser.error("--document-candidates requires --format json")
    if args.document_candidates and args.only not in (None, "entry_points"):
        parser.error("--document-candidates requires the entry-point checker")
    try:
        root = checked_root(args.root)
    except ValueError as exc:
        print(f"audit_bundle: {exc}", file=sys.stderr)
        return 2
    result, code = run_bundle(root, fail_on=args.fail_on,
                              exclude=tuple(args.exclude), only=args.only, profile=args.profile,
                              document_candidates=args.document_candidates)
    if args.format == "json":
        print(json.dumps(result, sort_keys=True, indent=2, ensure_ascii=True))
    elif args.format == "html":
        print(render_html(result), end="")
    else:
        output = render_text(result)
        # A redirected console can use a legacy encoding even under -I.
        # Keep representable characters; escape the rest without losing the
        # audit's exit status or changing the caller's stdout configuration.
        encoding = getattr(sys.stdout, "encoding", None)
        if encoding:
            output = output.encode(encoding, errors="backslashreplace").decode(encoding)
        print(output, end="")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
