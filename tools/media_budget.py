#!/usr/bin/env python3
"""Offline, bounded inventory of repository-owned image file sizes.

This tool does not render images, fetch external URLs or estimate page-load bytes.
Budgets are project decisions, never GitHub, WCAG or web-performance limits.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import stat

IMAGE_EXTENSIONS = frozenset({".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".avif", ".apng"})
IGNORED_DIRECTORIES = frozenset({".git", ".venv", "venv", "node_modules", "__pycache__"})
MAX_ENTRIES = 10_000
MAX_DEPTH = 32
KIB = 1024


def _positive_kib(value: str) -> int:
    try:
        number = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("budget must be a positive integer KiB value") from error
    if not 1 <= number <= 1_000_000:
        raise argparse.ArgumentTypeError("budget must be between 1 and 1000000 KiB")
    return number


def _extension_limit(value: str) -> tuple[str, int]:
    extension, separator, amount = value.partition("=")
    extension = extension.lower()
    if not separator or extension not in IMAGE_EXTENSIONS:
        raise argparse.ArgumentTypeError("extension limit must use a supported suffix, e.g. .gif=512")
    return extension, _positive_kib(amount)


def _largest_count(value: str) -> int:
    try:
        count = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("largest count must be an integer") from error
    if not 0 <= count <= MAX_ENTRIES:
        raise argparse.ArgumentTypeError(f"largest count must be between 0 and {MAX_ENTRIES}")
    return count


def _is_redirect(info: os.stat_result) -> bool:
    """Reject symlinks and any detected Windows reparse point."""
    return (stat.S_ISLNK(info.st_mode)
            or bool(getattr(info, "st_file_attributes", 0)
                    & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))
            or bool(getattr(info, "st_reparse_tag", 0)))


def directory_totals(sizes: list[tuple[str, int]]) -> list[dict[str, object]]:
    """Group already-inventoried files by their top-level directory."""
    groups: dict[str, tuple[int, int]] = {}
    for path, size in sizes:
        parts = path.split('/')
        directory = parts[0] if len(parts) > 1 else '.'
        count, total = groups.get(directory, (0, 0))
        groups[directory] = count + 1, total + size
    return [dict(directory=directory, files=count, bytes=total)
            for directory, (count, total) in sorted(
                groups.items(), key=lambda item: (-item[1][1], item[0]))]


def extension_totals(sizes: list[tuple[str, int]]) -> list[dict[str, object]]:
    """Group already-inventoried files by lowercase filename extension."""
    groups: dict[str, tuple[int, int]] = {}
    for path, size in sizes:
        extension = Path(path).suffix.lower()
        count, total = groups.get(extension, (0, 0))
        groups[extension] = count + 1, total + size
    return [dict(extension=extension, files=count, bytes=total)
            for extension, (count, total) in sorted(
                groups.items(), key=lambda item: (-item[1][1], item[0]))]


def inspect(root: Path, max_file_bytes: int, max_total_bytes: int, *,
            group_by_directory: bool = False, largest_count: int = 5,
            max_directory_bytes: int | None = None,
            group_by_extension: bool = False,
            max_extension_bytes: int | None = None,
            extension_limits_bytes: dict[str, int] | None = None) -> dict[str, object]:
    """Inventory file *metadata* only; redirects are never followed.

    A non-regular media path, an unreadable directory, or a scan limit produces
    an incomplete result rather than a misleading PASS. The total is the sum
    of encountered regular image file sizes, not a browser transfer estimate.
    """
    if not 0 <= largest_count <= MAX_ENTRIES:
        raise ValueError(f"largest count must be between 0 and {MAX_ENTRIES}")
    if max_directory_bytes is not None and max_directory_bytes <= 0:
        raise ValueError("directory budget must be positive")
    if max_extension_bytes is not None and max_extension_bytes <= 0:
        raise ValueError("extension budget must be positive")
    limits = dict(extension_limits_bytes or {})
    for extension, limit in limits.items():
        if extension not in IMAGE_EXTENSIONS or type(limit) is not int or limit <= 0:
            raise ValueError("extension limits require lowercase supported suffixes and positive integer bytes")
    report: dict[str, object] = {
        "status": "incomplete", "files": 0, "total_bytes": 0,
        "max_file_bytes": max_file_bytes, "max_total_bytes": max_total_bytes,
        "largest": [], "findings": [], "errors": [],
    }
    if max_directory_bytes is not None:
        report["max_directory_bytes"] = max_directory_bytes
    if group_by_directory or max_directory_bytes is not None:
        report["by_directory"] = []
    if max_extension_bytes is not None:
        report["max_extension_bytes"] = max_extension_bytes
    if limits:
        report["extension_limits_bytes"] = limits
    if group_by_extension or max_extension_bytes is not None or limits:
        report["by_extension"] = []
    errors: list[str] = []
    findings: list[dict[str, object]] = []
    sizes: list[tuple[str, int]] = []
    try:
        # lstat(root) alone misses a redirect in an ancestor, for example
        # /tmp/alias/repository where alias is a symlink to an outside tree.
        # Check every lexical ancestor without resolving away that evidence.
        absolute_root = root.absolute()
        for component in reversed((absolute_root, *absolute_root.parents)):
            info = os.stat(component, follow_symlinks=False)
            if not stat.S_ISDIR(info.st_mode) or _is_redirect(info):
                raise OSError("root path includes a redirect or non-directory")
    except OSError:
        report["errors"] = ["Cannot inspect root without directory redirects"]
        return report

    stack: list[tuple[Path, int]] = [(root, 0)]
    entries_seen = 0
    while stack:
        directory, depth = stack.pop()
        try:
            with os.scandir(directory) as stream:
                entries = []
                for entry in stream:
                    if entries_seen + len(entries) >= MAX_ENTRIES:
                        raise ValueError("Scan exceeds entry inventory limit")
                    entries.append(entry)
                entries.sort(key=lambda entry: entry.name)
        except ValueError:
            errors.append(f"Scan exceeds {MAX_ENTRIES} directory entries")
            stack.clear()
            continue
        except OSError:
            errors.append(f"Cannot inspect directory: {directory.relative_to(root).as_posix() or '.'}")
            continue
        for entry in entries:
            entries_seen += 1
            relative = Path(entry.path).relative_to(root).as_posix()
            # Excluded trees are outside this inventory even when a path is
            # a symlink/junction. Do not inspect or follow their metadata.
            if entry.name in IGNORED_DIRECTORIES:
                continue
            try:
                # DirEntry.stat() reports st_nlink=0 on Windows, even for hard links.
                # An uncached path stat supplies link counts and avoids false PASS.
                info = os.stat(entry.path, follow_symlinks=False)
            except OSError:
                errors.append(f"Cannot inspect entry: {relative}")
                continue
            mode = info.st_mode
            if _is_redirect(info):
                errors.append(f"Skipped redirect: {relative}")
            elif stat.S_ISDIR(mode):
                if depth >= MAX_DEPTH:
                    errors.append(f"Scan exceeds {MAX_DEPTH} directory levels: {relative}")
                else:
                    stack.append((Path(entry.path), depth + 1))
            elif Path(entry.name).suffix.lower() in IMAGE_EXTENSIONS:
                if stat.S_ISREG(mode):
                    # A hard link can alias a file outside the selected checkout.
                    # Metadata alone cannot establish that all links are local.
                    if info.st_nlink != 1:
                        errors.append(f"Skipped hard-linked media entry: {relative}")
                        continue
                    sizes.append((relative, info.st_size))
                    if info.st_size > max_file_bytes:
                        findings.append({"rule": "file_budget", "path": relative, "bytes": info.st_size})
                else:
                    errors.append(f"Skipped non-regular media entry: {relative}")
    total = sum(size for _, size in sizes)
    if total > max_total_bytes:
        findings.append({"rule": "total_budget", "path": "", "bytes": total})
    if "by_directory" in report:
        groups = directory_totals(sizes)
        report["by_directory"] = groups
        if max_directory_bytes is not None:
            for group in groups:
                if int(group["bytes"]) > max_directory_bytes:
                    findings.append({"rule": "directory_budget", "path": group["directory"],
                                     "bytes": group["bytes"]})
    if "by_extension" in report:
        groups = extension_totals(sizes)
        report["by_extension"] = groups
        for group in groups:
            limit = limits.get(str(group["extension"]), max_extension_bytes)
            if limit is not None and int(group["bytes"]) > limit:
                findings.append({"rule": "extension_budget", "path": group["extension"],
                                 "bytes": group["bytes"]})
    findings.sort(key=lambda f: (str(f["rule"]), str(f["path"])))
    report.update(
        status="incomplete" if errors else "findings" if findings else "ok",
        files=len(sizes), total_bytes=total,
        largest=[{"path": path, "bytes": size} for path, size in
                 sorted(sizes, key=lambda item: (-item[1], item[0]))[:largest_count]],
        findings=findings, errors=sorted(errors),
    )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."),
                        help="existing repository directory (default: current directory)")
    parser.add_argument("--max-file-kib", type=_positive_kib, default=1024,
                        help="per-image file-size budget in KiB (default: 1024)")
    parser.add_argument("--max-total-kib", type=_positive_kib, default=8192,
                        help="all inventoried images combined in KiB (default: 8192)")
    parser.add_argument("--max-directory-kib", type=_positive_kib,
                        help="optional budget per top-level directory or root-file group in KiB")
    parser.add_argument("--max-extension-kib", type=_positive_kib,
                        help="optional budget per lowercase image filename extension in KiB")
    parser.add_argument("--extension-limit", type=_extension_limit, action="append",
                        default=[], metavar=".EXT=KIB",
                        help="override the budget for a specific suffix; repeat for different suffixes")
    parser.add_argument("--largest", type=_largest_count, default=5, metavar="N",
                        help=f"list up to N largest images (0-{MAX_ENTRIES}, default: 5)")
    parser.add_argument("--group-by-directory", action="store_true",
                        help="include totals by top-level directory (root files use .)")
    parser.add_argument("--group-by-extension", action="store_true",
                        help="include totals by lowercase image filename extension")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)
    limits = {}
    for extension, amount in args.extension_limit:
        if extension in limits:
            parser.error(f"duplicate extension limit: {extension}")
        limits[extension] = amount * KIB
    report = inspect(args.root, args.max_file_kib * KIB, args.max_total_kib * KIB,
                     group_by_directory=args.group_by_directory, largest_count=args.largest,
                     group_by_extension=args.group_by_extension,
                     extension_limits_bytes=limits,
                     max_extension_bytes=(args.max_extension_kib * KIB
                                          if args.max_extension_kib is not None else None),
                     max_directory_bytes=(args.max_directory_kib * KIB
                                          if args.max_directory_kib is not None else None))
    if args.format == "json":
        print(json.dumps(report, sort_keys=True, ensure_ascii=True))
    else:
        print(f"Media budget: {str(report['status']).upper()} "
              f"({report['files']} files, {report['total_bytes']} bytes on disk)")
        for item in report["findings"]:
            print(f"- {item['rule']} {ascii(item['path'])}: {item['bytes']} bytes")
        for message in report["errors"]:
            print(f"- INCOMPLETE: {ascii(message)}")
        for item in report["largest"]:
            print(f"  largest: {ascii(item['path'])} ({item['bytes']} bytes)")
        for item in report.get("by_directory", []):
            print(f"  directory: {ascii(item['directory'])} "
                  f"({item['files']} files, {item['bytes']} bytes)")
        for extension, limit in sorted(report.get("extension_limits_bytes", {}).items()):
            print(f"  extension limit: {extension} ({limit} bytes)")
        for item in report.get("by_extension", []):
            print(f"  extension: {item['extension']} "
                  f"({item['files']} files, {item['bytes']} bytes)")
    return {"ok": 0, "findings": 1, "incomplete": 2}[str(report["status"])]


if __name__ == "__main__":
    raise SystemExit(main())
