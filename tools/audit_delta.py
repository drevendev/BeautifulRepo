#!/usr/bin/env python3
"""Compare two BeautifulRepo entry-point JSON audits without executing either target."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import stat
import sys

LIMIT = 1024 * 1024
MAX_FINDINGS = 4096
SEVERITIES = ("error", "warning", "info")
RULE = re.compile(r"[a-z][a-z0-9_.-]{0,79}\Z")


class ReportError(ValueError):
    """Malformed or unsupported local audit evidence."""


def _is_redirect(info) -> bool:
    """Catch symlinks and detected Windows reparse points, not just junctions."""
    return (stat.S_ISLNK(info.st_mode)
            or bool(getattr(info, "st_file_attributes", 0)
                    & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))
            or bool(getattr(info, "st_reparse_tag", 0)))


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ReportError("Duplicate JSON object key.")
        result[key] = value
    return result


def _reject_constant(_value: str) -> None:
    # Python accepts NaN and infinities by default; RFC 8259 does not.
    raise ReportError("Non-standard JSON numeric constant.")


def load_report(filename: str, label: str) -> dict:
    path = Path(filename)
    selected = path if path.is_absolute() else Path.cwd() / path
    try:
        # Inspect lexical ancestors before resolution, including those before "..".
        # This is a preflight, not a race-free filesystem containment boundary.
        for component in reversed((selected, *selected.parents)):
            info = component.lstat()
            if _is_redirect(info) or getattr(component, "is_junction", lambda: False)():
                raise ReportError(f"{label}: redirected report path or parent.")
        if not stat.S_ISREG(info.st_mode):
            raise ReportError(f"{label}: expected an ordinary report file.")
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        fd = os.open(selected, flags)
        with os.fdopen(fd, "rb") as stream:
            opened = os.fstat(stream.fileno())
            if not stat.S_ISREG(opened.st_mode) or _is_redirect(opened):
                raise ReportError(f"{label}: report must be an ordinary file.")
            raw = stream.read(LIMIT + 1)
        if len(raw) > LIMIT or b"\x00" in raw:
            raise ReportError(f"{label}: report exceeds 1 MiB or contains NUL bytes.")
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique_pairs,
                          parse_constant=_reject_constant)
    except ReportError:
        # Preserve deliberate, path-free validation reasons; ReportError inherits ValueError.
        raise
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        raise ReportError(f"{label}: cannot read a valid UTF-8 JSON report.") from exc
    if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        raise ReportError(f"{label}: expected repo_audit schema_version 1.")
    if not isinstance(data.get("findings"), list) or len(data["findings"]) > MAX_FINDINGS:
        raise ReportError(f"{label}: findings must be a bounded list.")
    counts = Counter()
    for item in data["findings"]:
        if not isinstance(item, dict):
            raise ReportError(f"{label}: invalid finding.")
        rule, severity = item.get("rule_id"), item.get("severity")
        if not isinstance(rule, str) or not RULE.fullmatch(rule) or severity not in SEVERITIES:
            raise ReportError(f"{label}: invalid rule or severity.")
        counts[severity] += 1
    summary = data.get("summary")
    if not isinstance(summary, dict) or set(summary) != set(SEVERITIES) or any(
        type(summary[level]) is not int or summary[level] != counts[level] for level in SEVERITIES
    ):
        raise ReportError(f"{label}: summary does not match findings.")
    documents, read_files = data.get("documents"), data.get("read_files")
    if (not isinstance(documents, dict) or set(documents) != {"readme", "license", "contributing"}
            or any(value is not None and (not isinstance(value, str) or not value)
                   for value in documents.values())
            or not isinstance(read_files, list) or len(read_files) > 16
            or any(not isinstance(value, str) or not value for value in read_files)):
        raise ReportError(f"{label}: missing or invalid audited-document coverage.")
    selected_paths = [value for value in documents.values() if value is not None]
    if (len(set(selected_paths)) != len(selected_paths)
            or len(set(read_files)) != len(read_files)
            or not set(read_files).issubset(selected_paths)):
        raise ReportError(f"{label}: contradictory audited-document coverage.")
    profile = data.get("profile", "public")
    if profile not in ("public", "internal", "private"):
        raise ReportError(f"{label}: unsupported audit profile.")
    return data


def unread_document_roles(report: dict) -> list[str]:
    """List selected roles without a successful read; absent roles are not unread."""
    return [role for role in ("readme", "license", "contributing")
            if report["documents"][role] is not None
            and report["documents"][role] not in report["read_files"]]


def compare(before: dict, after: dict) -> dict:
    first, second = before.get("profile", "public"), after.get("profile", "public")
    if first != second:
        raise ReportError("Audit profiles differ; compare reports with the same --profile.")
    def counts(report):
        return Counter((item["severity"], item["rule_id"]) for item in report["findings"])
    old, new = counts(before), counts(after)
    changes = [
        {"severity": severity, "rule_id": rule, "before": old[severity, rule],
         "after": new[severity, rule], "delta": new[severity, rule] - old[severity, rule]}
        for severity, rule in sorted(set(old) | set(new), key=lambda x: (SEVERITIES.index(x[0]), x[1]))
        if old[severity, rule] != new[severity, rule]
    ]
    changed_roles = [role for role in ("readme", "license", "contributing")
                     if before["documents"][role] != after["documents"][role]]
    files_changed = sorted(before["read_files"]) != sorted(after["read_files"])
    coverage_details = {
        "changed_document_roles": changed_roles,
        "read_files_changed": files_changed,
        "read_file_count_before": len(before["read_files"]),
        "read_file_count_after": len(after["read_files"]),
        "unread_document_roles_before": unread_document_roles(before),
        "unread_document_roles_after": unread_document_roles(after),
    }
    return {"schema_version": 1, "audit_schema_version": 1, "profile": first,
            "coverage_changed": bool(changed_roles or files_changed),
            "coverage_details": coverage_details,
            "before": {level: before["summary"][level] for level in SEVERITIES},
            "after": {level: after["summary"][level] for level in SEVERITIES},
            "changes": changes}


def remaining_rule_counts(report: dict) -> list[dict]:
    """Inventory all after-report rule counts, including unchanged findings."""
    counts = Counter((item["severity"], item["rule_id"]) for item in report["findings"])
    return [
        {"severity": severity, "rule_id": rule, "count": counts[severity, rule]}
        for severity, rule in sorted(counts, key=lambda x: (SEVERITIES.index(x[0]), x[1]))
    ]


def unread_document_lines(details: dict) -> list[str]:
    return [f"Selected but unread ({side}): " + ", ".join(details[f"unread_document_roles_{side}"])
            for side in ("before", "after") if details[f"unread_document_roles_{side}"]]


def render_text(delta: dict) -> str:
    lines = ["BeautifulRepo audit delta (offline; count changes, not verified fixes)",
             "Coverage changed: " + ("YES - review the entry-point documents inspected."
                                   if delta["coverage_changed"] else "no")]
    if delta["coverage_changed"]:
        details = delta["coverage_details"]
        if details["changed_document_roles"]:
            lines.append("Changed entry-point roles: " + ", ".join(details["changed_document_roles"]))
        if details["read_files_changed"]:
            lines.append(f"Inspected-file selection changed: {details['read_file_count_before']} -> "
                         f"{details['read_file_count_after']} entries (paths withheld).")
    lines.extend(unread_document_lines(delta["coverage_details"]))
    for level in SEVERITIES:
        lines.append(f"{level.capitalize()}: {delta['before'][level]} -> {delta['after'][level]}")
    if not delta["changes"]:
        lines.append("No changes to rule counts.")
    else:
        lines.append("Changed rule counts:")
        for item in delta["changes"]:
            lines.append(f"  {item['severity'].upper()} [{item['rule_id']}]: "
                         f"{item['before']} -> {item['after']} ({item['delta']:+d})")
    if "remaining" in delta:
        lines.append("Remaining rule counts (after):")
        if not delta["remaining"]:
            lines.append("  None reported.")
        for item in delta["remaining"]:
            lines.append(f"  {item['severity'].upper()} [{item['rule_id']}]: {item['count']}")
    if "signals" in delta:
        lines.extend(signal_lines(delta["signals"]))
    lines.append("A decreased count is not proof of a repaired experience; verify changes and coverage manually.")
    return "\n".join(lines) + "\n"



def render_markdown(delta: dict) -> str:
    """Render a path-free Markdown summary suitable for a PR."""
    details = delta["coverage_details"]
    lines = [
        "## Repository entry-point audit delta",
        "",
        "_Offline rule counts; not verification of repaired behavior._",
        "",
        f"**Audit profile:** {delta['profile']}",
        f"**Coverage changed:** {'YES' if delta['coverage_changed'] else 'no'}",
    ]
    if delta["coverage_changed"]:
        if details["changed_document_roles"]:
            lines.append("Changed document roles: " + ", ".join(details["changed_document_roles"]))
        if details["read_files_changed"]:
            lines.append(
                f"Inspected-file selection: {details['read_file_count_before']} -> "
                f"{details['read_file_count_after']} entries (paths withheld)."
            )
    lines.extend(unread_document_lines(details))
    lines.extend(["", "| Severity | Before | After | Delta |", "| --- | ---: | ---: | ---: |"])
    for level in SEVERITIES:
        before, after = delta["before"][level], delta["after"][level]
        lines.append(f"| {level} | {before} | {after} | {after - before:+d} |")
    lines.append("")
    if delta["changes"]:
        lines.extend(["| Rule ID | Severity | Before | After | Delta |",
                      "| --- | --- | ---: | ---: | ---: |"])
        for item in delta["changes"]:
            lines.append(
                f"| {item['rule_id']} | {item['severity']} | "
                f"{item['before']} | {item['after']} | {item['delta']:+d} |"
            )
    else:
        lines.append("No rule-count changes.")
    if "remaining" in delta:
        lines.extend(["", "### Remaining rule counts (after)", ""])
        if delta["remaining"]:
            lines.extend(["| Rule ID | Severity | Count |", "| --- | --- | ---: |"])
            for item in delta["remaining"]:
                lines.append(f"| {item['rule_id']} | {item['severity']} | {item['count']} |")
        else:
            lines.append("None reported.")
    if "signals" in delta:
        lines.extend(["", "### Selected exit signals", ""])
        lines.extend(f"- {line}" for line in signal_lines(delta["signals"]))
    lines.extend([
        "",
        "> A lower finding count does not prove a repaired experience. "
        "Review the source diff, observed behavior and coverage separately.",
    ])
    return "\n".join(lines) + "\n"


def has_increase(delta: dict, threshold: str) -> bool:
    """Report positive rule-count changes at or above an opted-in severity."""
    if threshold == "never":
        return False
    levels = SEVERITIES[:SEVERITIES.index(threshold) + 1]
    return any(item["severity"] in levels and item["delta"] > 0
               for item in delta["changes"])


def has_remaining(delta: dict, threshold: str) -> bool:
    """Report findings still present after the change at or above a severity."""
    if threshold == "never":
        return False
    levels = SEVERITIES[:SEVERITIES.index(threshold) + 1]
    return any(delta["after"][level] > 0 for level in levels)


def parse_rule_id(value: str) -> str:
    """Accept the same bounded rule ID syntax used in saved reports."""
    if not RULE.fullmatch(value):
        raise argparse.ArgumentTypeError("expected a lowercase audit rule ID")
    return value


def selected_signals(result: dict, after: dict, args: argparse.Namespace) -> list[dict]:
    """Evaluate every enabled exit policy, even when an earlier one triggered."""
    signals = []
    for option, value, triggered in (
        ("--fail-on-increase", args.fail_on_increase,
         has_increase(result, args.fail_on_increase)),
        ("--fail-on-after", args.fail_on_after,
         has_remaining(result, args.fail_on_after)),
        ("--fail-on-coverage-change", None, result["coverage_changed"]),
        ("--fail-on-unread-documents", None,
         bool(unread_document_lines(result["coverage_details"]))),
    ):
        enabled = (value != "never" if value is not None
                   else getattr(args, option[2:].replace("-", "_")))
        if enabled:
            signals.append({"option": option, "value": value, "triggered": bool(triggered)})
    if args.fail_on_rule:
        present = {item["rule_id"] for item in after["findings"]}
        for rule in sorted(set(args.fail_on_rule)):
            signals.append({"option": "--fail-on-rule", "value": rule,
                            "triggered": rule in present})
    if args.fail_on_rule_increase:
        increased = {item["rule_id"] for item in result["changes"] if item["delta"] > 0}
        for rule in sorted(set(args.fail_on_rule_increase)):
            signals.append({"option": "--fail-on-rule-increase", "value": rule,
                            "triggered": rule in increased})
    return signals


def signal_lines(signals: list[dict]) -> list[str]:
    if not signals:
        return ["No opt-in exit signals selected."]
    lines = []
    for signal in signals:
        option = signal["option"]
        if signal["value"] is not None:
            option += " " + signal["value"]
        status = "triggered" if signal["triggered"] else "not triggered"
        lines.append(f"{option}: {status}")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", help="saved JSON from repo_audit.py --format json")
    parser.add_argument("after", help="saved JSON from repo_audit.py --format json")
    parser.add_argument("--format", choices=("text", "json", "markdown"), default="text")
    parser.add_argument("--show-signals", action="store_true",
                        help="include each selected exit signal and whether it triggered")
    parser.add_argument("--show-remaining", action="store_true",
                        help="include all after-report rule counts, even when unchanged")
    parser.add_argument("--fail-on-increase", choices=("never", *SEVERITIES), default="never",
                        help="exit 1 for any increased rule count at or above this severity")
    parser.add_argument("--fail-on-after", choices=("never", *SEVERITIES), default="never",
                        help="exit 1 for any remaining after-report finding at or above this severity")
    parser.add_argument("--fail-on-rule", action="append", type=parse_rule_id,
                        default=[], metavar="RULE",
                        help="exit 1 for an exact rule ID in the after report (repeatable)")
    parser.add_argument("--fail-on-rule-increase", action="append", type=parse_rule_id,
                        default=[], metavar="RULE",
                        help="exit 1 for an increased count of an exact rule at any severity (repeatable)")
    parser.add_argument("--fail-on-coverage-change", action="store_true",
                        help="exit 1 when audited document roles or inspected files change")
    parser.add_argument("--fail-on-unread-documents", action="store_true",
                        help="exit 1 for selected but unread documents in either report")
    args = parser.parse_args(argv)
    try:
        before = load_report(args.before, "before")
        after = load_report(args.after, "after")
        result = compare(before, after)
        if args.show_remaining:
            result["remaining"] = remaining_rule_counts(after)
    except ReportError as exc:
        print(f"audit_delta: {exc}", file=sys.stderr)
        return 2
    signals = selected_signals(result, after, args)
    if args.show_signals:
        result["signals"] = signals
    if args.format == "json":
        print(json.dumps(result, ensure_ascii=True, indent=2, sort_keys=True))
    elif args.format == "markdown":
        print(render_markdown(result), end="")
    else:
        print(render_text(result), end="")
    return int(any(signal["triggered"] for signal in signals))


if __name__ == "__main__":
    raise SystemExit(main())
