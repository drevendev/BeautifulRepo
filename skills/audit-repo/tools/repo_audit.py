#!/usr/bin/env python3
"""Read-only, offline checks for a repository's reader-facing entry points.

This is a bounded source inspection, not a renderer, security scanner, license
classifier, or beauty score. It never imports or executes the target project.
"""
from __future__ import annotations

import argparse
import bisect
import json
import os
from pathlib import Path
import re
import stat
import sys
from html.parser import HTMLParser
from typing import Any

MAX_DOCUMENT_BYTES = 500 * 1024
MAX_DIRECTORY_ENTRIES = 4096
LOCATIONS = (".github", "", "docs")
DOCUMENT_SUFFIXES = (".md", ".markdown", ".rst", ".txt", "")
LEVELS = {"error": 0, "warning": 1, "info": 2}
PROFILES = ("public", "internal", "private")
# Heuristic for common context-dependent labels in simple inline Markdown links.
# Paired backslashes leave the opening bracket active; source spans exclude them.
# This is not a renderer or a WCAG link-purpose decision.
# Cap destination scans: repeated unterminated `[here](` prefixes must not
# trigger quadratic work on a permitted 500 KiB README.
VAGUE_INLINE_LINK = re.compile(
    r"(?<!\\)(?:\\\\)*(?<!!)\[([^\[\]\r\n]{1,80})\]\([^\r\n)]{0,2048}\)"
)
# Bounded, single-line full and collapsed Markdown reference links. Require a
# source definition before reporting: bracketed prose is not itself a link.
VAGUE_REFERENCE_USE = re.compile(
    r"(?<!\\)(?:\\\\)*(?<!!)\[([^\[\]\r\n]{1,80})\]\[([^\[\]\r\n]{0,128})\]"
)
VAGUE_REFERENCE_DEFINITION = re.compile(
    r"^ {0,3}\[([^\[\]\r\n]{1,128})\]:[ \t]*(?:<([^<>\r\n]*)>|([^\s<>]+))"
    r"""(?:[ \t]+(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\((?:\\.|[^()\\])*\)))?"""
    r"[ \t]*$"
)
# A defined [label] is a shortcut link. Exclude attached image syntax and
# labels following another bracketed link part; definitions are filtered below.
VAGUE_REFERENCE_SHORTCUT = re.compile(
    r"(?<!\\)(?:\\\\)*(?<!!)(?<!\])\[([^\[\]\r\n]{1,80})\](?![\[(])"
)
VAGUE_LINK_LABELS = frozenset({
    "here", "click here", "read more", "learn more", "more info", "this link",
})
# NTFS junctions redirect like directory symlinks, but only lstat's reparse tag shows them.
JUNCTION_REPARSE_TAG = getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", 0xA0000003)
MARKDOWN_LINE_END_RE = re.compile(r"(?<=\n)|(?<=\r)(?!\n)")
# Lines that stand alone as a block: ATX headings, setext underlines, thematic breaks.
BLOCK_BOUNDARY_LINE = re.compile(r" {0,3}(?:#{1,6}(?:[ \t]|$)|=+[ \t]*$|-+[ \t]*$|(?:[*_][ \t]*){3,}$)")


class AuditInputError(ValueError):
    """An invalid target or an incomplete directory inventory."""


def finding(rule: str, severity: str, path: str, line: int | None,
            message: str, remedy: str, *,
            location: dict[str, dict[str, int]] | None = None) -> dict[str, Any]:
    result = {"rule_id": rule, "severity": severity, "path": path, "line": line,
              "message": message, "remediation": remedy}
    if location is not None:
        result["location"] = location
    return result


def _source_span(line_starts: list[int], start: int, end: int
                 ) -> dict[str, dict[str, int]]:
    """Map decoded-text offsets to one-based positions, with an exclusive end.

    line_starts contains the start of each existing line, not a trailing
    sentinel for a file without a final newline. Offsets count Unicode code
    points in the decoded text, not UTF-8 bytes or rendered columns.
    """
    def position(offset: int) -> dict[str, int]:
        index = bisect.bisect_right(line_starts, offset) - 1
        return {"line": index + 1, "column": offset - line_starts[index] + 1}

    return {"start": position(start), "end": position(end)}


def _is_redirect(path: Path) -> bool:
    """Return True for a symbolic link or an NTFS junction; neither is followed."""
    try:
        info = path.lstat()
    except OSError:
        return False
    return (stat.S_ISLNK(info.st_mode)
            or getattr(info, "st_reparse_tag", 0) == JUNCTION_REPARSE_TAG)


def _inventory(root: Path, findings: list[dict[str, Any]]) -> dict[str, list[Path]]:
    inventory: dict[str, list[Path]] = {}
    for location in LOCATIONS:
        directory = root / location
        try:
            # Unlike is_dir(), lstat preserves permission and other I/O errors
            # on Python 3.14+; only a missing optional location is absent.
            try:
                info = directory.lstat()
            except FileNotFoundError:
                if not location:
                    raise
                inventory[location] = []
                continue
            if (stat.S_ISLNK(info.st_mode)
                    or getattr(info, "st_reparse_tag", 0) == JUNCTION_REPARSE_TAG):
                findings.append(finding("path.symlink", "warning", location, None,
                                        "Directory symlink or junction was not followed.",
                                        "Audit a stable checkout with ordinary directories."))
                inventory[location] = []
                continue
            if not stat.S_ISDIR(info.st_mode):
                if not location:
                    raise AuditInputError("Cannot inspect the target's entry-point directories.")
                inventory[location] = []
                continue
            with os.scandir(directory) as entries:
                names = []
                for entry in entries:
                    if len(names) >= MAX_DIRECTORY_ENTRIES:
                        raise AuditInputError("Directory inventory exceeds the bounded scan limit.")
                    names.append(directory / entry.name)
                inventory[location] = sorted(names, key=lambda p: (p.name.casefold(), p.name))
        except OSError:
            raise AuditInputError("Cannot inspect the target's entry-point directories.") from None
    return inventory


def _candidates(inventory: dict[str, list[Path]], stem: str,
                locations: tuple[str, ...] = LOCATIONS) -> list[Path]:
    ranks = {stem.casefold() + suffix: i for i, suffix in enumerate(DOCUMENT_SUFFIXES)}
    result = []
    for location in locations:
        matches = [p for p in inventory[location] if p.name.casefold() in ranks]
        result.extend(sorted(matches, key=lambda p: (ranks[p.name.casefold()], p.name)))
    return result


def _read_document(path: Path, root: Path, findings: list[dict[str, Any]],
                   read_files: list[str]) -> str | None:
    relative = path.relative_to(root).as_posix()
    try:
        # A stable checkout is required: these checks are not a hostile-filesystem sandbox.
        source_info = path.lstat()
        # A hard link can refer to an outside file while appearing ordinary.
        # Refuse aliases before opening; check again on the open descriptor.
        if (_is_redirect(path) or not stat.S_ISREG(source_info.st_mode)
                or source_info.st_nlink > 1):
            findings.append(finding("path.non_regular", "error", relative, None,
                                    "Selected document is not a single-linked regular file; it was not read.",
                                    "Use a single-linked regular file, not a redirect, alias or special device."))
            return None
        flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(path, flags)
        with os.fdopen(fd, "rb") as handle:
            opened_info = os.fstat(handle.fileno())
            if (not stat.S_ISREG(opened_info.st_mode)
                    or opened_info.st_nlink > 1):
                raise OSError("not regular, single-linked file")
            raw = handle.read(MAX_DOCUMENT_BYTES + 1)
        if len(raw) > MAX_DOCUMENT_BYTES:
            findings.append(finding("document.too_large", "error", relative, None,
                                    "Document exceeds the 500 KiB inspection limit; it was not parsed.",
                                    "Move detailed material to linked documents; rerun the audit."))
            return None
        text = raw.decode("utf-8-sig")
        if "\x00" in text:
            raise UnicodeError("NUL in text")
        read_files.append(relative)
        return text
    except UnicodeError:
        findings.append(finding("document.encoding", "error", relative, None,
                                "Document is not readable UTF-8 text.",
                                "Save a text document as UTF-8 and rerun the audit."))
    except OSError:
        findings.append(finding("document.unreadable", "error", relative, None,
                                "Selected document could not be read.",
                                "Check its permissions and audit a stable local checkout."))
    return None


def _split_lines(text: str) -> list[str]:
    """Split after each Markdown line ending (\\n, \\r\\n or \\r), keeping the ending.

    str.splitlines also breaks at \\f, \\v, \\x1c-\\x1e, \\x85, U+2028 and U+2029,
    which Markdown treats as ordinary characters. A masked copy that blanks them
    would then have fewer lines than its source.
    """
    parts = MARKDOWN_LINE_END_RE.split(text)
    if parts and parts[-1] == "":
        parts.pop()
    return parts


def _masked(text: str) -> str:
    return "".join(char if char in "\r\n" else " " for char in text)


def _mask_code_spans(source: str) -> str:
    runs = list(re.finditer(r"`+", source))
    by_width: dict[int, list[int]] = {}
    for i, run in enumerate(runs):
        by_width.setdefault(run.end() - run.start(), []).append(i)
    chars = list(source)
    i = 0
    while i < len(runs):
        start = runs[i].start()
        # Outside a code span, an odd backslash run escapes the first backtick.
        # A closing run, however, always uses its full raw width.
        preceding = start
        while preceding and source[preceding - 1] == "\\":
            preceding -= 1
        start += (start - preceding) % 2
        width = runs[i].end() - start
        candidates = by_width.get(width, [])
        j = bisect.bisect_right(candidates, i)
        if j == len(candidates):
            i += 1
            continue
        end = candidates[j]
        for pos in range(start, runs[end].end()):
            if chars[pos] not in "\r\n":
                chars[pos] = " "
        i = end + 1
    return "".join(chars)


def _fence_content(line: str) -> tuple[str, int]:
    """Peel blockquote markers for fence detection without shifting source offsets.

    A bounded source heuristic, not a complete CommonMark container parser.
    """
    marker = re.compile(r" {0,3}>[ \t]?")
    depth = pos = 0
    # Match at successive offsets instead of copying the shrinking suffix at
    # every nesting level. Even a very deep quote needs only one final slice.
    while match := marker.match(line, pos):
        pos = match.end()
        depth += 1
    return line[pos:], depth


def visible_source(text: str, *, mask_inline: bool = True) -> str:
    """Mask common fenced code/comments, preserving source line numbers.

    This intentionally implements a bounded Markdown subset, not a renderer.
    """
    lines = []
    active: tuple[str, int, int] | None = None
    in_comment = False
    for line in _split_lines(text):
        if active is not None:
            content, quote_depth = _fence_content(line)
            if active[2] and quote_depth < active[2]:
                # The containing blockquote ended; do not hide outside prose.
                active = None
            else:
                match = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", content.rstrip("\r\n"))
                if (match and quote_depth == active[2]
                        and match[1][0] == active[0]
                        and len(match[1]) >= active[1]
                        and not match[2].strip()):
                    active = None
                lines.append(_masked(line))
                continue
        # Inline examples of comment delimiters must not open real comments.
        outside_code = _mask_code_spans(line)
        cursor = 0
        pieces = []
        while cursor < len(line):
            if in_comment:
                closing = line.find("-->", cursor)
                if closing < 0:
                    pieces.append(_masked(line[cursor:]))
                    break
                pieces.append(_masked(line[cursor:closing + 3]))
                cursor = closing + 3
                in_comment = False
            else:
                opening = outside_code.find("<!--", cursor)
                if opening < 0:
                    pieces.append(line[cursor:])
                    break
                pieces.append(line[cursor:opening])
                cursor = opening
                in_comment = True
        visible_line = "".join(pieces)
        content, quote_depth = _fence_content(visible_line)
        match = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", content.rstrip("\r\n"))
        if match and not (match[1][0] == "`" and "`" in match[2]):
            active = (match[1][0], len(match[1]), quote_depth)
            lines.append(_masked(visible_line))
        else:
            lines.append(visible_line)
    source = "".join(lines)
    return _mask_code_spans_by_block(source) if mask_inline else source


def _mask_code_spans_by_block(source: str) -> str:
    """Mask code spans block by block: a span never crosses a blank line or a heading.

    GitHub renders a lone backtick as plain text, so two stray backticks in
    different paragraphs must not hide everything between them.
    """
    masked: list[str] = []
    block: list[str] = []

    def flush() -> None:
        if block:
            masked.append(_mask_code_spans("".join(block)))
            block.clear()

    for line in _split_lines(source):
        content = line.rstrip("\r\n")
        if not content.strip():
            flush()
            masked.append(line)
        elif BLOCK_BOUNDARY_LINE.match(content):
            flush()
            masked.append(_mask_code_spans(line))
        else:
            block.append(line)
    flush()
    return "".join(masked)


class _HTMLFacts(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.headings: list[tuple[int, int]] = []
        self.images: list[tuple[int, dict[str, str | None]]] = []
        self.duplicate_image_attrs: list[tuple[int, str]] = []
        self._heading: tuple[int, int] | None = None
        self._heading_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "img":
            # HTML ignores later duplicate attributes. dict(attrs) would instead
            # keep the last value and could misclassify alt/role/source findings.
            first_attrs: dict[str, str | None] = {}
            for name, value in attrs:
                if name in first_attrs:
                    if name in {"src", "alt", "role", "aria-label", "aria-labelledby", "aria-hidden"}:
                        self.duplicate_image_attrs.append((self.getpos()[0], name))
                    continue
                first_attrs[name] = value
            self.images.append((self.getpos()[0], first_attrs))
        if re.fullmatch(r"h[1-6]", tag):
            self._heading = (self.getpos()[0], int(tag[1]))
            self._heading_text = []

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "img":
            self.handle_starttag(tag, attrs)

    def handle_data(self, data: str) -> None:
        if self._heading is not None:
            self._heading_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self._heading and tag == f"h{self._heading[1]}":
            if "".join(self._heading_text).strip():
                self.headings.append(self._heading)
            self._heading = None


def _is_repository_raw_asset(url: str) -> bool:
    """Identify GitHub-hosted raw images that depend on a remote/session."""
    return bool(re.match(
        r"^https?://(?:raw\.githubusercontent\.com/|"
        r"github\.com/[^/?#]+/[^/?#]+/raw/)", url, re.IGNORECASE,
    ))


def _has_owner_contact(text: str) -> bool:
    """Recognize an explicit owner/contact/support heading or labelled field."""
    heading = re.search(
        r"(?im)^ {0,3}#{1,6}[ \t]+(?:owners?|ownership|owning team|"
        r"maintainers?|contacts?|support|help desk|team)(?:\b|[ \t:/&-])", text,
    )
    field = re.search(
        r"(?im)^ {0,3}(?:owner|owning team|maintainer|contact|"
        r"support(?: channel)?|team):[ \t]*\S+", text,
    )
    return bool(heading or field)


def _balanced_bare_destination(destination: str) -> bool:
    """Reject unmatched parentheses; escaped parentheses are literal."""
    depth = 0
    for match in re.finditer(r"\\[\\()]|[()]", destination):
        token = match[0]
        if token == "(":
            depth += 1
        elif token == ")":
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


def _absolute_image_findings(text: str, visible: str, path: str,
                             html_images: list[tuple[int, dict[str, str | None]]]
                             ) -> list[dict[str, Any]]:
    """Report common inline/reference Markdown images and HTML <img> raw URLs."""
    findings: list[dict[str, Any]] = []
    lines = [line.rstrip("\r\n") for line in _split_lines(visible)]
    references: dict[str, str] = {}
    # A non-HTTP definition can win, but arbitrary trailing prose cannot.
    definition = re.compile(
        r"^ {0,3}\[([^\]\r\n]{1,128})\]:[ \t]*(?:<([^<>\r\n]*)>|([^\s<>]+))"
        r"""(?:[ \t]+(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\((?:\\.|[^()\\])*\)))?"""
        r"[ \t]*$"
    )
    # Paired backslashes escape each other, not the following image marker.
    inline = re.compile(r"(?<!\\)(?:\\\\)*!\[[^\]\r\n]{0,256}\]\(\s*<?(https?://[^\s)>]+)", re.I)
    referenced = re.compile(r"(?<!\\)(?:\\\\)*!\[([^\]\r\n]{0,256})\]\[([^\]\r\n]{0,128})\]")
    shortcut = re.compile(r"(?<!\\)(?:\\\\)*!\[([^\]\r\n]{1,256})\](?![\[(])")

    raw_lines = [line.rstrip("\r\n") for line in _split_lines(text)]
    for raw_line, line in zip(raw_lines, lines, strict=True):
        # A code mask can erase invalid trailing prose or alter a valid URL.
        # Validate original syntax but exclude definitions in hidden regions.
        match = definition.match(raw_line)
        if match:
            prefix_end = match.end(1) + 2
            if raw_line[:prefix_end] != line[:prefix_end]:
                continue
            destination = match[2] if match[2] is not None else match[3]
            if match[3] is not None and not _balanced_bare_destination(destination):
                continue
            references.setdefault(" ".join(match[1].casefold().split()), destination)

    def record(line_number: int) -> None:
        findings.append(finding(
            "readme.absolute_repo_asset", "warning", path, line_number,
            "Image uses a GitHub raw URL that may fail in clones, mirrors or private views.",
            "Prefer a checked-in repository-relative image path; review any external dependency.",
        ))

    for number, line in enumerate(lines, 1):
        for match in inline.finditer(line):
            if _is_repository_raw_asset(match[1]):
                record(number)
        for match in referenced.finditer(line):
            label = " ".join((match[2] or match[1]).casefold().split())
            if label and _is_repository_raw_asset(references.get(label, "")):
                record(number)
        for match in shortcut.finditer(line):
            label = " ".join(match[1].casefold().split())
            if _is_repository_raw_asset(references.get(label, "")):
                record(number)
    for number, attrs in html_images:
        if _is_repository_raw_asset(attrs.get("src") or ""):
            record(number)
    return findings


def _inspect_markdown(text: str, path: str, *,
                      source_spans: bool = False) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    visible = visible_source(text)
    source_lines = _split_lines(visible)
    lines = [line.rstrip("\r\n") for line in source_lines]
    # Only complete one-line definitions qualify. Preserve the first valid
    # definition even when its destination is empty; a later duplicate
    # cannot turn it into a nonempty destination for this heuristic.
    reference_definitions: dict[str, bool] = {}
    definitions_by_line: dict[int, re.Match[str]] = {}
    raw_lines = [line.rstrip("\r\n") for line in _split_lines(text)]
    for index, (raw_line, line) in enumerate(zip(raw_lines, lines, strict=True)):
        # Validate original syntax: masking backticks can remove invalid
        # trailing text or corrupt a valid destination/title. The masked
        # prefix still excludes definitions inside supported literal regions.
        match = VAGUE_REFERENCE_DEFINITION.match(raw_line)
        if match:
            prefix_end = match.end(1) + 2  # Include the closing bracket and colon.
            if raw_line[:prefix_end] != line[:prefix_end]:
                continue
            destination = match[2] if match[2] is not None else match[3]
            if match[3] is not None and not _balanced_bare_destination(destination):
                continue
            reference_definitions.setdefault(" ".join(match[1].split()).casefold(),
                                             bool(destination))
            definitions_by_line[index] = match
    line_starts = [0]
    if source_spans:
        for source_line in source_lines[:-1]:
            line_starts.append(line_starts[-1] + len(source_line))
    heading_lines = [line.rstrip("\r\n")
                     for line in _split_lines(visible_source(text, mask_inline=False))]
    html = _HTMLFacts()
    # HTMLParser counts LF only; normalize its input without changing the
    # Markdown source used for exact spans. CRLF and bare CR are line breaks.
    html.feed(visible.replace("\r\n", "\n").replace("\r", "\n"))
    html.close()
    for line, name in html.duplicate_image_attrs:
        findings.append(finding(
            "image.duplicate_attribute", "warning", path, line,
            f"HTML image repeats the {name!r} attribute; the first value is used.",
            "Remove the duplicate attribute and review the rendered image and alternative.",
        ))
    findings.extend(_absolute_image_findings(text, visible, path, html.images))
    headings = list(html.headings)
    setext_underline_index = -1
    for index, line in enumerate(lines):
        heading_line = heading_lines[index]
        # rstrip() instead of a lazy `(.+?)\s*$`, which backtracks quadratically on
        # a long run of trailing spaces.
        atx = re.match(r" {0,3}(#{1,6})[ \t]+(.+)", heading_line.rstrip())
        if atx and atx[2].strip("# \t"):
            headings.append((index + 1, len(atx[1])))
        elif index and heading_lines[index - 1].strip() and re.fullmatch(r" {0,3}(?:=+|-+)[ \t]*", heading_line):
            previous_line = heading_lines[index - 1]
            # A thematic break or a consumed underline is not paragraph text.
            # Do not let it become a phantom title/section on the next line.
            thematic_break = re.fullmatch(
                r" {0,3}(?:(?:-[ \t]*){3,}|(?:\*[ \t]*){3,}|(?:_[ \t]*){3,})",
                previous_line,
            )
            if (index - 1 != setext_underline_index and not thematic_break
                    and not previous_line.lstrip().startswith(("|", "#", ">", "<"))):
                headings.append((index, 1 if heading_line.strip().startswith("=") else 2))
                setext_underline_index = index
        for link in VAGUE_INLINE_LINK.finditer(line):
            label = " ".join(link[1].split()).casefold().strip(" .,!?")
            if label in VAGUE_LINK_LABELS:
                location = (_source_span(
                    line_starts, line_starts[index] + link.start(1) - 1,
                    line_starts[index] + link.end(),
                ) if source_spans else None)
                findings.append(finding(
                    "link.vague_text", "info", path, index + 1,
                    "Inline Markdown link uses a context-dependent label.",
                    "Review its rendered context; prefer link text naming the destination.",
                    location=location,
                ))
        for link in VAGUE_REFERENCE_USE.finditer(line):
            label = " ".join(link[1].split()).casefold().strip(" .,!?")
            reference = " ".join((link[2] or link[1]).split()).casefold()
            if label in VAGUE_LINK_LABELS and reference_definitions.get(reference):
                location = (_source_span(
                    line_starts, line_starts[index] + link.start(1) - 1,
                    line_starts[index] + link.end(),
                ) if source_spans else None)
                findings.append(finding(
                    "link.vague_text", "info", path, index + 1,
                    "Reference-style Markdown link uses a context-dependent label.",
                    "Review its rendered context; prefer link text naming the destination.",
                    location=location,
                ))
        definition = definitions_by_line.get(index)
        for link in VAGUE_REFERENCE_SHORTCUT.finditer(line):
            # Punctuation can be ignored for advice, not for reference identity.
            reference = " ".join(link[1].split()).casefold()
            label = reference.strip(" .,!?")
            if (label not in VAGUE_LINK_LABELS
                    or not reference_definitions.get(reference)
                    or (definition and link.start(1) == definition.start(1))):
                continue
            location = (_source_span(
                line_starts, line_starts[index] + link.start(1) - 1,
                line_starts[index] + link.end(),
            ) if source_spans else None)
            findings.append(finding(
                "link.vague_text", "info", path, index + 1,
                "Shortcut reference-style Markdown link uses a context-dependent label.",
                "Review its rendered context; prefer link text naming the destination.",
                location=location,
            ))
        placeholder = re.search(r"\{\{[A-Z][A-Z0-9_]*\}\}|\b(?:TODO|TBD|FIXME)\b", line)
        if placeholder:
            location = (_source_span(
                line_starts, line_starts[index] + placeholder.start(),
                line_starts[index] + placeholder.end(),
            ) if source_spans else None)
            findings.append(finding("readme.placeholder", "warning", path, index + 1,
                                    "Possible unfilled placeholder in reader-facing text.",
                                    "Replace unfinished prose, or verify that the token is intentional.",
                                    location=location))
        # Code masks preserve offsets, but blanked inline code is not an
        # empty source description. Require adjacent image delimiters and
        # honor paired backslashes, as in the raw-asset checks above.
        if any(not heading_line[match.start(1):match.end(1)].strip()
               for match in re.finditer(r"(?<!\\)(?:\\\\)*!\[(\s*)\](?:\(|\[)", line)):
            findings.append(finding("image.empty_alt", "info", path, index + 1,
                                    "Markdown image has empty alternative text; human review is needed.",
                                    "Keep it empty for decoration; describe information-bearing images."))
        if (line.lstrip().startswith("|") and heading_line.lstrip().startswith("|")
                and index + 1 < len(lines)):
            # Strip at most one boundary pipe on either side: adjacent pipes
            # represent empty cells. Keep inline code visible as header content.
            cells = heading_line.strip().removeprefix("|").removesuffix("|").split("|")
            separator = heading_lines[index + 1].strip().removeprefix("|").removesuffix("|").split("|")
            if (len(cells) > 1 and len(cells) == len(separator)
                    and all(not cell.strip() for cell in cells)
                    and all(re.fullmatch(r"\s*:?-{3,}:?\s*", cell) for cell in separator)):
                findings.append(finding("table.empty_headers", "warning", path, index + 1,
                                        "Table header cells are empty; this may be a layout table.",
                                        "Use a list for layout, or give a genuine data table meaningful headers."))
    headings.sort()
    if not any(level == 1 for _, level in headings):
        findings.append(finding("readme.title", "warning", path, 1,
                                "No nonempty level-one title was found in supported heading syntax.",
                                "Add a clear Markdown or HTML title; check the rendered result."))
    previous = 0
    first_title = True
    for line, level in headings:
        if level > previous + 1:
            findings.append(finding("heading.skipped_level", "warning", path, line,
                                    f"Heading level jumps from {previous} to {level}.",
                                    "Use a meaningful heading hierarchy rather than levels chosen for size."))
        if level == 1 and not first_title:
            findings.append(finding("heading.multiple_titles", "info", path, line,
                                    "Another level-one title was found.",
                                    "Check whether it should be a subsection instead."))
        if level == 1:
            first_title = False
        previous = level
    for line, attrs in html.images:
        # A role attribute is a whitespace-separated fallback list. The common
        # `none presentation` pairing is decorative; a later decorative token
        # must not override a first explicit non-decorative role (e.g. `img`).
        # Full unsupported-role fallback and conflict resolution need a browser.
        # HTML space-separated tokens use ASCII whitespace, not Python's
        # Unicode whitespace (e.g. NBSP is part of a role token).
        role_tokens = re.findall(r"[^ \t\n\r\f]+", (attrs.get("role") or "").lower())
        decorative_role = bool(role_tokens and role_tokens[0] in {"none", "presentation"})
        # Whitespace alone cannot yield a nonempty accessible name.
        # This does not resolve aria-labelledby targets or compute browser names.
        named = any((attrs.get(key) or "").strip()
                    for key in ("aria-label", "aria-labelledby"))
        if "alt" not in attrs and not decorative_role and not named and attrs.get("aria-hidden") != "true":
            findings.append(finding("image.missing_alt", "warning", path, line,
                                    "HTML image has no alt attribute or supported explicit naming/decorative marker.",
                                    "Add meaningful alt text, or explicitly mark a decorative image."))
        elif "alt" in attrs and not (attrs["alt"] or "").strip():
            findings.append(finding("image.empty_alt", "info", path, line,
                                    "HTML image has empty alternative text; this can be correct for decoration.",
                                    "Verify its purpose; empty alt is not automatically an accessibility defect."))
    return findings


def audit_repository(target: str | Path, *, profile: str = "public",
                     source_spans: bool = False,
                     document_candidates: bool = False) -> dict[str, Any]:
    if profile not in PROFILES:
        raise AuditInputError("profile must be public, internal or private.")
    try:
        root = Path(target).resolve(strict=True)
        if not root.is_dir():
            raise AuditInputError("Target must be an existing directory.")
    except (OSError, RuntimeError, ValueError):
        raise AuditInputError("Target must be an existing readable directory.") from None
    findings: list[dict[str, Any]] = []
    read_files: list[str] = []
    inventory = _inventory(root, findings)
    readmes = _candidates(inventory, "README")
    licenses = _candidates(inventory, "LICENSE", ("",)) + _candidates(inventory, "LICENCE", ("",)) + _candidates(inventory, "COPYING", ("",))
    contributing = _candidates(inventory, "CONTRIBUTING")
    selected = {"readme": readmes[:1], "license": licenses[:1], "contributing": contributing[:1]}
    documents: dict[str, str | None] = {}
    for kind, paths in selected.items():
        documents[kind] = paths[0].relative_to(root).as_posix() if paths else None
        if not paths:
            severity = {"readme": "error", "license": "warning", "contributing": "info"}[kind]
            remedy = "Inspect the documented scope; add a real document or provide an intentional alternative."
            if kind == "license" and profile != "public":
                severity = "info"
                remedy = "State internal-use terms in the README or link the company policy."
            findings.append(finding(f"{kind}.missing", severity, ".", None,
                                    f"No dedicated {kind} document found in the supported local locations.",
                                    remedy))
            continue
        text = _read_document(paths[0], root, findings, read_files)
        if text is None:
            continue
        relative = documents[kind]
        assert relative is not None
        if not text.strip():
            findings.append(finding(f"{kind}.empty", "error" if kind == "readme" else "warning",
                                    relative, 1, "Selected document is empty.",
                                    "Replace the empty file with useful project-specific information."))
        elif kind == "readme":
            is_markdown = paths[0].suffix.lower() in {".md", ".markdown"}
            if is_markdown:
                findings.extend(_inspect_markdown(text, relative, source_spans=source_spans))
            else:
                findings.append(finding("readme.unsupported_format", "info", relative, None,
                                        "README was found, but its format is outside the Markdown checks.",
                                        "Review the rendered document manually; it is not treated as missing."))
            if profile != "public":
                source = visible_source(text, mask_inline=False) if is_markdown else text
                if not _has_owner_contact(source):
                    findings.append(finding(
                        "readme.owner_contact", "warning", relative, None,
                        "No explicit owner, maintainer, contact or support section was found.",
                        "Name the owning team and an approved internal contact or support route.",
                    ))
    findings.sort(key=lambda f: (LEVELS[f["severity"]], f["path"], f["line"] or 0, f["rule_id"]))
    if source_spans:
        for item in findings:
            item.setdefault("location", None)
    report = {"schema_version": 1, "documents": documents, "read_files": sorted(read_files),
              "summary": {level: sum(f["severity"] == level for f in findings) for level in LEVELS},
              "findings": findings}
    if document_candidates:
        report["document_candidates"] = {
            kind: [path.relative_to(root).as_posix() for path in paths]
            for kind, paths in (("readme", readmes), ("license", licenses),
                                ("contributing", contributing))
        }
    # Opt-in keys keep the default public JSON and text contracts unchanged.
    if profile != "public":
        report["profile"] = profile
    return report


def exit_status(report: dict[str, Any], fail_on: str) -> int:
    if fail_on == "never":
        return 0
    return int(bool(report["summary"]["error"] or (fail_on == "warning" and report["summary"]["warning"])))


def render_text(report: dict[str, Any]) -> str:
    def safe(value: str) -> str:
        return json.dumps(value, ensure_ascii=True)[1:-1]
    lines = ["BeautifulRepo entry-point audit (offline; no score)"]
    for item in report["findings"]:
        location = safe(item["path"]) + (f":{item['line']}" if item['line'] else "")
        lines.extend((f"{item['severity'].upper()} [{item['rule_id']}] {location}: {item['message']}",
                      f"  Next: {item['remediation']}"))
    counts = report["summary"]
    lines.append(f"Summary: {counts['error']} error(s), {counts['warning']} warning(s), {counts['info']} informational finding(s).")
    lines.append("Source inspection only: no network requests, project execution or compliance certification.")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", default=".", help="local repository directory (default: current directory)")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--source-spans", action="store_true",
                        help="opt in to JSON source locations when the scanner can determine them")
    parser.add_argument("--document-candidates", action="store_true",
                        help="include ordered local entry-point candidate paths in JSON")
    parser.add_argument("--profile", choices=PROFILES, default="public",
                        help="locally selected guidance profile; no remote visibility is inspected")
    parser.add_argument("--fail-on", choices=("error", "warning", "never"), default="error",
                        help="failure threshold; informational findings never fail a valid audit")
    args = parser.parse_args(argv)
    if args.source_spans and args.format != "json":
        parser.error("--source-spans requires --format json")
    if args.document_candidates and args.format != "json":
        parser.error("--document-candidates requires --format json")
    try:
        report = audit_repository(args.root, profile=args.profile,
                                  source_spans=args.source_spans,
                                  document_candidates=args.document_candidates)
    except AuditInputError as exc:
        print(f"repo_audit: {exc}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(json.dumps(report, ensure_ascii=True, indent=2, sort_keys=True))
    else:
        print(render_text(report), end="")
    return exit_status(report, args.fail_on)


if __name__ == "__main__":
    raise SystemExit(main())
