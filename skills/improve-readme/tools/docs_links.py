#!/usr/bin/env python3
"""Check repository-owned relative destinations in Markdown files without network access."""
from __future__ import annotations

import argparse
from bisect import bisect_right
import fnmatch
from html.entities import html5
import os
import re
import stat
import string
import sys
from pathlib import Path, PureWindowsPath
from urllib.parse import unquote, urlsplit
from typing import NamedTuple

# Version control and installed dependency trees are never repository-owned documentation.
SKIPPED_DIRECTORIES = frozenset({".git", "node_modules"})

# NTFS junctions redirect like directory symlinks, but lstat reports them only by tag.
JUNCTION_REPARSE_TAG = getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", 0xA0000003)
MAX_LINK_HOPS = 40
# Windows reads a component such as "C:" or "c:file" as a drive; joining one would
# replace the repository root, so such a component is never joined.
DRIVE_PREFIX_RE = re.compile(r"^[A-Za-z]:")
ESCAPES_ROOT = "escapes repository root"
CASE_MISMATCH = "letter case differs from the name on disk (GitHub is case-sensitive)"
# Windows reserves these device names in every folder, with or without an extension.
WINDOWS_RESERVED_NAME_RE = re.compile(
    r"^(?:CON|PRN|AUX|NUL|COM[0-9\u00b9\u00b2\u00b3]|LPT[0-9\u00b9\u00b2\u00b3])(?:\..*)?$",
    re.IGNORECASE,
)

FENCE_RE = re.compile(r"^ {0,3}(?P<fence>\x60{3,}|~{3,})(?P<info>.*)$")
CLOSING_FENCE_RE = re.compile(r"^ {0,3}(?P<fence>\x60{3,}|~{3,})[ \t]*$")
LIST_MARKER_RE = re.compile(
    r"^(?P<marker>(?:[*+-]|[0-9]{1,9}[.)]))(?P<padding>[ \t]+)(?P<body>.*)$"
)
EMPTY_LIST_MARKER_RE = re.compile(
    r"^(?P<marker>(?:[*+-]|[0-9]{1,9}[.)]))[ \t]*$"
)
ATX_HEADING_RE = re.compile(r"^#{1,6}(?:[ \t]+|$)")
SETEXT_UNDERLINE_RE = re.compile(r"^(?:=+|-+)[ \t]*$")
THEMATIC_BREAK_RE = re.compile(
    r"^(?:(?:\*[ \t]*){3,}|(?:_[ \t]*){3,}|(?:-[ \t]*){3,})$"
)
BLOCK_QUOTE_RE = re.compile(r"^>[ \t]?")
TYPE1_HTML_BLOCK_OPEN_RE = re.compile(
    r"^ {0,3}<(?P<tag>script|pre|style)(?=[ \t>]|$)", re.IGNORECASE
)
TYPE1_HTML_BLOCK_CLOSE_RE = re.compile(
    r"</(?:script|pre|style)>", re.IGNORECASE
)
TYPE2_HTML_COMMENT_OPEN_RE = re.compile(r"^ {0,3}<!--")
TYPE2_HTML_COMMENT_CLOSE_RE = re.compile(r"-->")
# GFM raw HTML block types 3–5: each closes only at its own delimiter.
# Types 6 and 7 close at a blank line; type 7 cannot interrupt a paragraph.
TYPE3_HTML_BLOCK_OPEN_RE = re.compile(r"^ {0,3}<\?")
TYPE4_HTML_BLOCK_OPEN_RE = re.compile(r"^ {0,3}<![A-Z]")
TYPE5_HTML_BLOCK_OPEN_RE = re.compile(r"^ {0,3}<!\[CDATA\[")
HTML_BLOCK_345_STARTS = (
    (TYPE3_HTML_BLOCK_OPEN_RE, "?>"),
    (TYPE4_HTML_BLOCK_OPEN_RE, ">"),
    (TYPE5_HTML_BLOCK_OPEN_RE, "]]>"),
)
# Exact GFM type-6 tag names (not arbitrary inline tags such as <a>).
# Type 6 may interrupt a paragraph; its content is raw HTML until a blank line.
# GFM whitespace after a tag includes VT/FF; CR/LF are parsed as line endings.
TYPE6_BLOCK_TAGS = (
    "address|article|aside|base|basefont|blockquote|body|caption|center|"
    "col|colgroup|dd|details|dialog|dir|div|dl|dt|fieldset|figcaption|"
    "figure|footer|form|frame|frameset|h1|h2|h3|h4|h5|h6|head|header|hr|"
    "html|iframe|legend|li|link|main|menu|menuitem|nav|noframes|ol|optgroup|"
    "option|p|param|section|source|summary|table|tbody|td|tfoot|th|thead|"
    "title|tr|track|ul"
)
TYPE6_HTML_BLOCK_OPEN_RE = re.compile(
    rf"^ {{0,3}}</?(?:{TYPE6_BLOCK_TAGS})(?=[ \t\v\f]|/?>|$)", re.IGNORECASE
)
# GFM type 7: a complete standalone opening/closing HTML tag, at block start.
# Recognize tags in linear time, without a general HTML/Markdown parser.
TYPE7_HTML_WHITESPACE = " \t\v\f"


def _is_type7_html_block_start(line: str) -> bool:
    """Recognize complete standalone type-7 tags with at most 3 indent columns."""
    indent, pos = _leading_indent_columns(line)
    if indent > 3 or pos >= len(line) or line[pos] != "<":
        return False
    pos += 1
    closing = pos < len(line) and line[pos] == "/"
    if closing:
        pos += 1
    if pos >= len(line) or not ("A" <= line[pos] <= "Z" or "a" <= line[pos] <= "z"):
        return False
    pos += 1
    while pos < len(line) and line[pos].isascii() and (
        line[pos].isalnum() or line[pos] == "-"
    ):
        pos += 1

    whitespace = TYPE7_HTML_WHITESPACE
    if closing:
        while pos < len(line) and line[pos] in whitespace:
            pos += 1
        return pos < len(line) and line[pos] == ">" and not line[pos + 1:].strip(whitespace)

    while pos < len(line):
        if line[pos] == ">":
            return not line[pos + 1:].strip(whitespace)
        if line[pos:pos + 2] == "/>":
            return not line[pos + 2:].strip(whitespace)
        if line[pos] not in whitespace:
            return False

        while pos < len(line) and line[pos] in whitespace:
            pos += 1
        if pos >= len(line):
            return False
        if line[pos] == ">" or line[pos:pos + 2] == "/>":
            continue
        if not ("A" <= line[pos] <= "Z" or "a" <= line[pos] <= "z"
                or line[pos] in "_:"):
            return False
        pos += 1
        while pos < len(line) and line[pos].isascii() and (
            line[pos].isalnum() or line[pos] in ":._-"
        ):
            pos += 1

        after_name = pos
        while pos < len(line) and line[pos] in whitespace:
            pos += 1
        if pos < len(line) and line[pos] == "=":
            pos += 1
            while pos < len(line) and line[pos] in whitespace:
                pos += 1
            if pos >= len(line):
                return False
            if line[pos] in "\"'":
                quote = line[pos]
                pos = line.find(quote, pos + 1)
                if pos < 0:
                    return False
                pos += 1
            else:
                value_start = pos
                while pos < len(line) and line[pos] not in whitespace + ">":
                    if line[pos] in "\"'\x60=<":
                        return False
                    pos += 1
                if pos == value_start:
                    return False
        else:
            # Revisit the spaces after an unvalued attribute: they delimit
            # the next attribute, or permit a terminal > or />.
            pos = after_name
    return False

MARKDOWN_WHITESPACE = " \t\r\n"
# cmark-gfm stops reading a bare link destination at its 33rd unclosed '(' (see
# manual_scan_link_url_2), and CommonMark allows such a limit. It also keeps
# lines full of "[a](" from costing one scan to the end of the line per link.
MAX_DESTINATION_PARENS = 32
BLANK_LINE_RE = re.compile(r"\r?\n[ \t]*\r?\n")
MARKDOWN_LINE_END_RE = re.compile(r"(?<=\n)|(?<=\r)(?!\n)")
INLINE_HTML_COMMENT_RE = re.compile(
    r"<!--(?!>|->)(?:(?!--).)*?-->", re.DOTALL
)
CHARACTER_REFERENCE_RE = re.compile(
    r"&(?:#(?P<dec>[0-9]{1,7})|#[xX](?P<hex>[0-9A-Fa-f]{1,6})|(?P<named>[A-Za-z][A-Za-z0-9]*));"
)


def split_markdown_lines(text: str) -> list[str]:
    """Split after each Markdown line ending (\\n, \\r\\n or \\r), keeping the ending.

    str.splitlines also breaks at \\f, \\v, \\x1c-\\x1e, \\x85, U+2028 and U+2029,
    which Markdown treats as ordinary characters. A masked copy that blanks them
    would then have fewer lines than its source.
    """
    parts = MARKDOWN_LINE_END_RE.split(text)
    if parts and parts[-1] == "":
        parts.pop()
    return parts


def _decode_character_references(value: str) -> str:
    """Decode only GFM-valid, semicolon-terminated character references."""
    def replace(match):
        named = match.group("named")
        if named is not None:
            return html5.get(named + ";", match.group(0))

        digits = match.group("hex") or match.group("dec")
        base = 16 if match.group("hex") is not None else 10
        code_point = int(digits, base)
        if code_point == 0 or code_point > 0x10FFFF or 0xD800 <= code_point <= 0xDFFF:
            return "\uFFFD"
        return chr(code_point)

    return CHARACTER_REFERENCE_RE.sub(replace, value)


def _iter_inline_link_candidates(line: str):
    """Yield (link-use start, destination start) for balanced inline links.

    Both offsets are source-character indices, not byte offsets. An image
    begins at '!' when it is not escaped; other links begin at '['.
    """
    opened: list[int] = []
    starts: list[int] = []
    closing: dict[int, int] = {}
    position = 0
    while position < len(line):
        char = line[position]
        if char == "\\" and position + 1 < len(line) and line[position + 1] in string.punctuation:
            position += 2
            continue
        if char == "[":
            opened.append(position)
            starts.append(position)
        elif char == "]" and opened:
            closing[opened.pop()] = position
        position += 1

    for start in starts:
        close = closing.get(start)
        if close is not None and close + 1 < len(line) and line[close + 1] == "(":
            destination = close + 2
            while destination < len(line) and line[destination] in MARKDOWN_WHITESPACE:
                destination += 1
            origin = start
            if start and line[start - 1] == "!" and not _is_backslash_escaped(line, start - 1):
                origin -= 1
            yield origin, destination


def _iter_inline_link_starts(line: str):
    """Yield destination starts in the existing inline scanner order."""
    for _, destination in _iter_inline_link_candidates(line):
        yield destination


def _consume_title_and_close(line: str, position: int):
    """Return the index after an inline link's closing ')' or None."""
    while position < len(line) and line[position] in MARKDOWN_WHITESPACE:
        position += 1

    if position < len(line) and line[position] == ")":
        return position + 1
    if position >= len(line):
        return None

    opener = line[position]
    if opener in "\"'":
        closer = opener
    elif opener == "(":
        closer = ")"
    else:
        return None

    position += 1
    while position < len(line):
        char = line[position]
        if char == "\\" and position + 1 < len(line):
            position += 2
            continue
        if char == closer:
            position += 1
            while position < len(line) and line[position] in MARKDOWN_WHITESPACE:
                position += 1
            if position < len(line) and line[position] == ")":
                return position + 1
            return None
        position += 1
    return None


def _parse_destination(line: str, position: int):
    """Return (destination, end_index) for one inline link destination."""
    if position >= len(line):
        return None

    if line[position] == "<":
        position += 1
        chars = []
        while position < len(line):
            char = line[position]
            if char == "\\" and position + 1 < len(line):
                next_char = line[position + 1]
                if next_char in string.punctuation:
                    chars.append(next_char)
                    position += 2
                    continue
            if char in "\r\n":
                return None
            if char == ">":
                end = _consume_title_and_close(line, position + 1)
                if end is None:
                    return None
                return "".join(chars), end
            if char == "<":
                return None
            chars.append(char)
            position += 1
        return None

    chars = []
    depth = 0
    while position < len(line):
        char = line[position]
        if char == "\\" and position + 1 < len(line):
            next_char = line[position + 1]
            if next_char in string.punctuation:
                chars.append(next_char)
                position += 2
                continue
        if char == "(":
            depth += 1
            if depth > MAX_DESTINATION_PARENS:
                return None
            chars.append(char)
            position += 1
            continue
        if char == ")":
            if depth:
                depth -= 1
                chars.append(char)
                position += 1
                continue
            if not chars:
                return "", position + 1
            return "".join(chars), position + 1
        if char == " " or ord(char) < 0x20:
            if depth or not chars:
                return None
            end = _consume_title_and_close(line, position)
            if end is None:
                return None
            return "".join(chars), end
        chars.append(char)
        position += 1
    return None


def _is_backslash_escaped(text: str, position: int) -> bool:
    """Return whether the character at position is escaped by an odd backslash run."""
    backslashes = 0
    cursor = position - 1
    while cursor >= 0 and text[cursor] == "\\":
        backslashes += 1
        cursor -= 1
    return backslashes % 2 == 1


def _mask_inline_code_spans(text: str) -> str:
    """Mask GFM code spans while preserving offsets and line endings."""
    masked = list(text)
    position = 0

    while position < len(text):
        if text[position] != "`":
            position += 1
            continue

        run_start = position
        while position < len(text) and text[position] == "`":
            position += 1
        run_length = position - run_start

        if _is_backslash_escaped(text, run_start):
            continue

        cursor = position
        closing_end = None
        while cursor < len(text):
            next_start = text.find("`", cursor)
            if next_start == -1:
                break

            next_end = next_start
            while next_end < len(text) and text[next_end] == "`":
                next_end += 1

            if next_end - next_start == run_length:
                closing_end = next_end
                break
            cursor = next_end

        if closing_end is None:
            continue

        for index in range(run_start, closing_end):
            if masked[index] not in "\r\n":
                masked[index] = " "
        position = closing_end

    return "".join(masked)


def _mask_inline_html_comments(text: str) -> str:
    """Mask valid inline HTML comments only inside their Markdown block.

    Prefer reporting a questionable link over suppressing a real one: never mask
    across paragraph, heading, list, or block-quote boundaries.
    """
    masked = list(text)
    segment_start = 0
    offset = 0
    previous_quote_depth = 0

    def mask_segment(start: int, end: int) -> None:
        for match in INLINE_HTML_COMMENT_RE.finditer(text, start, end):
            if _is_backslash_escaped(text, match.start()):
                continue
            for index in range(match.start(), match.end()):
                if masked[index] not in "\r\n":
                    masked[index] = " "

    for raw_line in split_markdown_lines(text):
        line = raw_line.rstrip("\r\n")
        quote_depth = 0
        body = line
        while True:
            start = _block_quote_content_start(body)
            if start is None:
                break
            quote_depth += 1
            body = body[start:]

        blank = not body.strip(" \t")
        indent, index = _leading_indent_columns(body)
        stripped = body[index:]
        single_line_block = indent <= 3 and bool(
            ATX_HEADING_RE.match(stripped)
            or SETEXT_UNDERLINE_RE.match(stripped)
            or THEMATIC_BREAK_RE.match(stripped)
        )
        starts_new_block = (
            single_line_block or _list_item_interrupts_paragraph(body)
        )

        if blank or quote_depth != previous_quote_depth or starts_new_block:
            mask_segment(segment_start, offset)
            segment_start = offset + (len(raw_line) if blank else 0)

        offset += len(raw_line)
        if single_line_block:
            mask_segment(segment_start, offset)
            segment_start = offset
        previous_quote_depth = 0 if blank else quote_depth

    mask_segment(segment_start, len(text))
    return "".join(masked)


def _mask_inline_code_blocks(text: str) -> str:
    """Mask code spans within each non-blank inline block."""
    masked = []
    block_start = 0
    separators = list(BLANK_LINE_RE.finditer(text))

    for separator in separators + [None]:
        block_end = separator.start() if separator is not None else len(text)
        masked.append(_mask_inline_code_spans(text[block_start:block_end]))

        if separator is None:
            break
        masked.append(text[separator.start():separator.end()])
        block_start = separator.end()

    return "".join(masked)


def _leading_indent_columns(line: str):
    """Return (visual_columns, character_index) for leading spaces and tabs."""
    columns = 0
    index = 0
    while index < len(line):
        char = line[index]
        if char == " ":
            columns += 1
        elif char == "\t":
            columns += 4 - (columns % 4)
        else:
            break
        index += 1
    return columns, index


def _list_item_details(line: str, base_indent: int = 0):
    """Return (content column, body index) for a list marker in one container."""
    indent, index = _leading_indent_columns(line)
    if indent < base_indent or indent - base_indent > 3:
        return None

    remainder = line[index:]
    match = LIST_MARKER_RE.match(remainder)
    if match is not None:
        column = indent + len(match.group("marker"))
        padding_columns = 0
        for char in match.group("padding"):
            if char == " ":
                column += 1
                padding_columns += 1
            else:
                width = 4 - (column % 4)
                column += width
                padding_columns += width

        if not 1 <= padding_columns <= 4:
            return None

        return column, index + match.start("body")

    empty = EMPTY_LIST_MARKER_RE.match(remainder)
    if empty is not None:
        return indent + len(empty.group("marker")) + 1, len(line)

    return None


def _list_item_content_indent(line: str, base_indent: int = 0):
    """Return the absolute content column for a list marker, or None."""
    details = _list_item_details(line, base_indent)
    return details[0] if details is not None else None


def _list_item_interrupts_paragraph(line: str) -> bool:
    """Return whether this list marker may interrupt an open GFM paragraph."""
    indent, index = _leading_indent_columns(line)
    if indent > 3:
        return False

    match = LIST_MARKER_RE.match(line[index:])
    if match is None or not match.group("body").strip():
        return False

    marker = match.group("marker")
    if marker[0].isdigit():
        return int(marker[:-1]) == 1
    return True


def _consume_indent_columns(line: str, columns: int):
    """Return (prefix index, residual columns) after removing visual indentation."""
    visual = 0
    index = 0
    while index < len(line) and visual < columns:
        char = line[index]
        if char == " ":
            visual += 1
        elif char == "\t":
            visual += 4 - (visual % 4)
        else:
            break
        index += 1
    if visual < columns:
        return None
    return index, visual - columns


def _mask_list_item_code_blocks(text: str) -> str:
    """Mask code inside explicit list-item containers before root-level fence parsing."""
    lines = split_markdown_lines(text)
    masked = []
    index = 0
    paragraph_open = False
    while index < len(lines):
        raw_line = lines[index]
        if raw_line.endswith("\r\n"):
            line, ending = raw_line[:-2], "\r\n"
        elif raw_line.endswith(("\n", "\r")):
            line, ending = raw_line[:-1], raw_line[-1]
        else:
            line, ending = raw_line, ""

        if not line.strip(" \t"):
            masked.append(raw_line)
            paragraph_open = False
            index += 1
            continue

        details = _list_item_details(line)
        if details is None:
            indent, _ = _leading_indent_columns(line)
            opening = FENCE_RE.match(line)
            valid_fence = opening is not None and (
                opening.group("fence")[0] != "`" or "`" not in opening.group("info")
            )
            if valid_fence or _starts_nonparagraph_block(line):
                paragraph_open = False
            elif indent < 4 or paragraph_open:
                paragraph_open = True
            masked.append(raw_line)
            index += 1
            continue

        if paragraph_open and not _list_item_interrupts_paragraph(line):
            masked.append(raw_line)
            index += 1
            continue

        content_indent, body_index = details
        prefixes = [line[:body_index]]
        residuals = [0]
        inner_parts = [line[body_index:] + ending]
        inner_lengths = [len(inner_parts[-1])]
        index += 1
        while index < len(lines):
            raw_line = lines[index]
            if raw_line.endswith("\r\n"):
                line, ending = raw_line[:-2], "\r\n"
            elif raw_line.endswith(("\n", "\r")):
                line, ending = raw_line[:-1], raw_line[-1]
            else:
                line, ending = raw_line, ""
            if not line.strip(" \t"):
                prefixes.append(line)
                residuals.append(0)
                inner_parts.append(ending)
                inner_lengths.append(len(ending))
                index += 1
                continue
            indent, _ = _leading_indent_columns(line)
            if indent < content_indent:
                break
            consumed = _consume_indent_columns(line, content_indent)
            if consumed is None:
                break
            prefix_index, residual = consumed
            inner = " " * residual + line[prefix_index:] + ending
            prefixes.append(line[:prefix_index])
            residuals.append(residual)
            inner_parts.append(inner)
            inner_lengths.append(len(inner))
            index += 1
        inner_masked = _mask_markdown_code("".join(inner_parts))
        offset = 0
        for prefix, residual, inner_length in zip(prefixes, residuals, inner_lengths, strict=True):
            piece = inner_masked[offset:offset + inner_length]
            offset += inner_length
            masked.append(prefix + piece[residual:])
        paragraph_open = False
    return "".join(masked)


def _starts_nonparagraph_block(line: str) -> bool:
    """Recognize common top-level blocks that an indented code block may follow directly."""
    indent, index = _leading_indent_columns(line)
    if indent > 3:
        return False
    body = line[index:]
    return bool(
        ATX_HEADING_RE.match(body)
        or SETEXT_UNDERLINE_RE.match(body)
        or THEMATIC_BREAK_RE.match(body)
        or BLOCK_QUOTE_RE.match(body)
    )


def _mask_indented_code_blocks(text: str) -> str:
    """Mask GFM indented code while preserving paragraph and simple list precedence."""
    masked = []
    paragraph_open = False
    list_content_indent = None
    in_indented_code = False
    code_threshold = 4

    for raw_line in split_markdown_lines(text):
        if raw_line.endswith("\r\n"):
            line, ending = raw_line[:-2], "\r\n"
        elif raw_line.endswith(("\n", "\r")):
            line, ending = raw_line[:-1], raw_line[-1]
        else:
            line, ending = raw_line, ""

        if not line.strip(" \t"):
            masked.append(line + ending)
            paragraph_open = False
            continue

        indent, _ = _leading_indent_columns(line)
        if in_indented_code:
            if indent >= code_threshold:
                masked.append(" " * len(line) + ending)
                continue
            in_indented_code = False

        if list_content_indent is not None and indent < list_content_indent:
            list_content_indent = None

        if list_content_indent is None and _starts_nonparagraph_block(line):
            paragraph_open = False
            masked.append(line + ending)
            continue

        marker_indent = _list_item_content_indent(line)
        if marker_indent is not None:
            list_content_indent = marker_indent
            paragraph_open = True
            masked.append(line + ending)
            continue

        if list_content_indent is not None:
            relative_indent = indent - list_content_indent
            if relative_indent >= 4 and not paragraph_open:
                in_indented_code = True
                code_threshold = list_content_indent + 4
                masked.append(" " * len(line) + ending)
                continue
            paragraph_open = True
            masked.append(line + ending)
            continue

        if indent >= 4 and not paragraph_open:
            in_indented_code = True
            code_threshold = 4
            masked.append(" " * len(line) + ending)
            continue

        paragraph_open = not _starts_nonparagraph_block(line)
        masked.append(line + ending)

    return "".join(masked)


def _block_quote_content_start(line: str):
    """Return the content index after one explicit GFM block-quote marker."""
    indent, index = _leading_indent_columns(line)
    if indent > 3 or index >= len(line) or line[index] != ">":
        return None

    index += 1
    if index < len(line) and line[index] in " \t":
        index += 1
    return index


def _mask_block_quote_code_blocks(text: str) -> str:
    """Mask code inside explicit block-quote containers without shifting offsets."""
    lines = split_markdown_lines(text)
    masked = []
    index = 0

    while index < len(lines):
        raw_line = lines[index]
        if raw_line.endswith("\r\n"):
            line, ending = raw_line[:-2], "\r\n"
        elif raw_line.endswith(("\n", "\r")):
            line, ending = raw_line[:-1], raw_line[-1]
        else:
            line, ending = raw_line, ""

        content_start = _block_quote_content_start(line)
        if content_start is None:
            masked.append(raw_line)
            index += 1
            continue

        prefixes = []
        content_lengths = []
        inner_parts = []
        while index < len(lines):
            raw_line = lines[index]
            if raw_line.endswith("\r\n"):
                line, ending = raw_line[:-2], "\r\n"
            elif raw_line.endswith(("\n", "\r")):
                line, ending = raw_line[:-1], raw_line[-1]
            else:
                line, ending = raw_line, ""

            content_start = _block_quote_content_start(line)
            if content_start is None:
                break

            prefix = line[:content_start]
            content = line[content_start:] + ending
            prefixes.append(prefix)
            content_lengths.append(len(content))
            inner_parts.append(content)
            index += 1

        inner_masked = _mask_markdown_code("".join(inner_parts))
        offset = 0
        for prefix, content_length in zip(prefixes, content_lengths, strict=True):
            masked.append(prefix + inner_masked[offset:offset + content_length])
            offset += content_length

    return "".join(masked)



def _mask_fenced_and_type1_html_blocks(text: str, *, mask_type6: bool = True) -> str:
    """Mask fenced code and GFM raw HTML; HTML navigation keeps type-6/7 tags."""
    masked = []
    fence_char = None
    fence_length = 0
    in_type1_html = False
    in_type2_comment = False
    in_type345_end = None
    in_type6_html = False
    in_type7_html = False
    paragraph_open = False

    for raw_line in split_markdown_lines(text):
        if raw_line.endswith("\r\n"):
            line, ending = raw_line[:-2], "\r\n"
        elif raw_line.endswith(("\n", "\r")):
            line, ending = raw_line[:-1], raw_line[-1]
        else:
            line, ending = raw_line, ""

        if fence_char is not None:
            closing = CLOSING_FENCE_RE.match(line)
            if closing:
                marker = closing.group("fence")
                if marker[0] == fence_char and len(marker) >= fence_length:
                    fence_char = None
                    fence_length = 0
            masked.append(" " * len(line) + ending)
            continue

        if in_type1_html:
            masked.append(" " * len(line) + ending)
            if TYPE1_HTML_BLOCK_CLOSE_RE.search(line):
                in_type1_html = False
            continue

        if in_type2_comment:
            masked.append(" " * len(line) + ending)
            if TYPE2_HTML_COMMENT_CLOSE_RE.search(line):
                in_type2_comment = False
            continue

        if in_type345_end is not None:
            masked.append(" " * len(line) + ending)
            if in_type345_end in line:
                in_type345_end = None
            continue

        if in_type6_html or in_type7_html:
            if not line.strip(" \t"):
                # Both types 6 and 7 terminate only at a GFM blank line.
                in_type6_html = False
                in_type7_html = False
                paragraph_open = False
                masked.append(line + ending)
            else:
                # In the HTML-navigation view, retain real HTML tags without
                # allowing raw Markdown-looking fences to hide later tags.
                masked.append((" " * len(line) if mask_type6 else line) + ending)
            continue

        opening = FENCE_RE.match(line)
        if opening:
            marker = opening.group("fence")
            info = opening.group("info")
            if marker[0] != "`" or "`" not in info:
                fence_char = marker[0]
                fence_length = len(marker)
                paragraph_open = False
                masked.append(" " * len(line) + ending)
                continue

        if TYPE1_HTML_BLOCK_OPEN_RE.match(line):
            paragraph_open = False
            masked.append(" " * len(line) + ending)
            if not TYPE1_HTML_BLOCK_CLOSE_RE.search(line):
                in_type1_html = True
            continue

        if TYPE2_HTML_COMMENT_OPEN_RE.match(line):
            paragraph_open = False
            masked.append(" " * len(line) + ending)
            if not TYPE2_HTML_COMMENT_CLOSE_RE.search(line):
                in_type2_comment = True
            continue

        for opener, terminator in HTML_BLOCK_345_STARTS:
            if opener.match(line):
                paragraph_open = False
                masked.append(" " * len(line) + ending)
                if terminator not in line:
                    in_type345_end = terminator
                break
        else:
            if TYPE6_HTML_BLOCK_OPEN_RE.match(line):
                masked.append((" " * len(line) if mask_type6 else line) + ending)
                in_type6_html = True
                paragraph_open = False
            elif not paragraph_open and _is_type7_html_block_start(line):
                masked.append((" " * len(line) if mask_type6 else line) + ending)
                in_type7_html = True
            else:
                masked.append(line + ending)
                if not line.strip(" \t"):
                    paragraph_open = False
                elif _block_quote_content_start(line) is not None:
                    # A quoted paragraph may have lazy continuation lines.
                    paragraph_open = True
                elif _starts_nonparagraph_block(line):
                    paragraph_open = False
                elif not paragraph_open and REFERENCE_DEFINITION_RE.fullmatch(line):
                    # One-line definitions are block material, not paragraphs.
                    paragraph_open = False
                else:
                    indent, _ = _leading_indent_columns(line)
                    paragraph_open = indent < 4 or paragraph_open

    return "".join(masked)


def _mask_markdown_code(text: str, *, mask_type6: bool = True) -> str:
    """Mask literal regions; HTML navigation can restore actual type-6/7 markup."""
    text = _mask_list_item_code_blocks(text)
    block_masked = _mask_fenced_and_type1_html_blocks(text)
    indented_masked = _mask_indented_code_blocks(block_masked)
    quote_masked = _mask_block_quote_code_blocks(indented_masked)
    masked = _mask_inline_html_comments(_mask_inline_code_blocks(quote_masked))
    if mask_type6:
        return masked

    # Restore type-6/7 regions *after* Markdown masking. Otherwise
    # literal backticks/fences inside raw HTML can wrongly hide later <img>
    # and <a> tags in the HTML-navigation checker. Preserve original offsets.
    html_view = _mask_fenced_and_type1_html_blocks(text, mask_type6=False)
    return "".join(
        original if original != block else checked
        for block, original, checked in zip(block_masked, html_view, masked, strict=True)
    )


# GFM reference definitions: original one-line grammar plus a bounded,
# bounded continuation subset. List/quote-container definitions are excluded.
MAX_REFERENCE_CONTINUATION_CHARS = 4096
REFERENCE_DEFINITION_RE = re.compile(
    r"^ {0,3}\[(?P<label>(?:\\.|[^\[\]\\\r\n])+)\]:[ \t]*"
    r"(?P<target><(?:\\.|[^<>\r\n])*>|(?:\\.|[^\s\r\n])+)"
    r"(?:[ \t]+(?:\"(?:\\.|[^\"\\\r\n])*\"|'(?:\\.|[^'\\\r\n])*'|\((?:\\.|[^()\\\r\n])*\)))?[ \t]*$"
)
REFERENCE_PENDING_RE = re.compile(
    r"^ {0,3}\[(?P<label>(?:\\.|[^\[\]\\\r\n])+)\]:[ \t]*$"
)

REFERENCE_USE_RE = re.compile(
    r"!?\[(?P<text>(?:\\.|[^\[\]\\\r\n])+)\]"
    r"(?:\[(?P<label>(?:\\.|[^\[\]\\\r\n])*)\])?"
)


class MarkdownLinkLocation(NamedTuple):
    """One-based source-character anchor and unchanged legacy diagnostic line.

    The anchor points at the original link-use opener ('[' or image '!').
    In a multiline inline link, legacy diagnostics retain the destination's
    line, which can differ from the opening link-use line.
    """
    source_line: int
    source_column: int
    destination: str
    diagnostic_line: int


def _normalize_reference_label(label: str) -> str:
    """GFM label matching folds case and collapses whitespace."""
    return " ".join(label.split()).casefold()


def _unescape_reference_destination(value: str) -> str:
    """Decode GFM backslash punctuation escapes (entities resolve later)."""
    if value.startswith("<") and value.endswith(">"):
        value = value[1:-1]
    unescaped = []
    position = 0
    while position < len(value):
        if (value[position] == "\\" and position + 1 < len(value)
                and value[position + 1] in string.punctuation):
            unescaped.append(value[position + 1])
            position += 2
        else:
            unescaped.append(value[position])
            position += 1
    return "".join(unescaped)


def _reference_continuation(lines: list[str], index: int) -> str | None:
    """Return one short nonblank, non-code continuation; never scan farther."""
    if index >= len(lines):
        return None
    line = lines[index].rstrip("\r\n")
    indent, _ = _leading_indent_columns(line)
    if not line.strip() or indent > 3 or len(line) > MAX_REFERENCE_CONTINUATION_CHARS:
        return None
    return line.lstrip(" \t")


def _parse_reference_definition(lines: list[str], index: int):
    """Return (regex match, consumed physical lines) for the bounded subset.

    GFM permits one line ending before a destination and one before a title.
    Only the existing one-line destination/title grammar is interpreted.
    A failed candidate consumes nothing; following Markdown stays visible.
    """
    first = lines[index].rstrip("\r\n")
    match = REFERENCE_DEFINITION_RE.fullmatch(first)
    consumed = 1
    source = first
    if match is None:
        if REFERENCE_PENDING_RE.fullmatch(first) is None:
            return None
        continuation = _reference_continuation(lines, index + 1)
        if continuation is None or len(first) + len(continuation) + 1 > MAX_REFERENCE_CONTINUATION_CHARS:
            return None
        source = first + " " + continuation
        match = REFERENCE_DEFINITION_RE.fullmatch(source)
        if match is None:
            return None
        consumed = 2

    # A title on the next physical line is optional. Accept it only when the
    # complete concatenated candidate matches; otherwise keep the next line.
    continuation = _reference_continuation(lines, index + consumed)
    if (continuation is not None
            and len(source) + len(continuation) + 1 <= MAX_REFERENCE_CONTINUATION_CHARS):
        extended = REFERENCE_DEFINITION_RE.fullmatch(source + " " + continuation)
        if extended is not None:
            return extended, consumed + 1
    return match, consumed


def _extract_reference_definitions(masked: str):
    """Return definitions and a same-size source with definitions blanked.

    Definitions only begin at a block boundary; paragraph text cannot define
    links. The first matching label wins, with at most two continuation lines.
    """
    definitions = {}
    remaining = []
    at_block_start = True
    lines = list(split_markdown_lines(masked))
    index = 0
    while index < len(lines):
        raw_line = lines[index]
        line = raw_line.rstrip("\r\n")
        parsed = _parse_reference_definition(lines, index) if at_block_start else None
        if parsed is not None:
            match, consumed = parsed
            label = _normalize_reference_label(match.group("label"))
            if label:
                definitions.setdefault(
                    label, _unescape_reference_destination(match.group("target"))
                )
                for raw in lines[index:index + consumed]:
                    body = raw.rstrip("\r\n")
                    remaining.append(" " * len(body) + raw[len(body):])
                index += consumed
                at_block_start = True
                continue

        remaining.append(raw_line)
        # Headings, thematic breaks and setext underlines close a block.
        at_block_start = not line.strip() or _starts_nonparagraph_block(line)
        index += 1

    return definitions, "".join(remaining)


def _balanced_reference_candidates(visible: str, definitions: dict[str, str]):
    """Find bounded bracketed reference uses without destination masking.

    The same linear delimiter pass is shared by the raw-text precedence
    preflight and the masked final reference scan.
    """
    opened = []
    starts = []
    closing = {}
    delimiter = bytearray(len(visible))
    position = 0
    while position < len(visible):
        char = visible[position]
        if (char == "\\" and position + 1 < len(visible)
                and visible[position + 1] in string.punctuation):
            position += 2
            continue
        if char == "[":
            opened.append(position)
            starts.append(position)
            delimiter[position] = 1
        elif char == "]":
            delimiter[position] = 1
            if opened:
                closing[opened.pop()] = position
        position += 1

    prefix = [0]
    for marked in delimiter:
        prefix.append(prefix[-1] + marked)

    # (origin, opener, text-end, explicit-label opener, target, is-image)
    candidates = []
    consumed_labels = set()
    for start in starts:
        close = closing.get(start)
        if close is None:
            continue
        tail = close + 1
        if tail < len(visible) and visible[tail] == "(":
            # The established inline scanner owns these candidates.
            continue

        # A link label is bounded to 999 characters. Long balanced link
        # *text* is still valid when a separate short explicit label exists.
        text = (
            visible[start + 1:close]
            if close - start <= 1000 and prefix[start + 1] == prefix[close]
            else None
        )
        label_end = closing.get(tail) if tail < len(visible) and visible[tail] == "[" else None
        explicit = (
            label_end is not None
            and label_end - tail <= 1000
            and prefix[tail + 1] == prefix[label_end]
        )
        if explicit:
            explicit_label = visible[tail + 1:label_end]
            label = explicit_label if explicit_label else text
        else:
            label = text
        if not label or not label.strip():
            continue
        destination = definitions.get(_normalize_reference_label(label))
        if destination is None:
            continue

        origin = start
        if start and visible[start - 1] == "!" and not _is_backslash_escaped(visible, start - 1):
            origin -= 1
        candidates.append((origin, start, close, tail if explicit else None,
                           destination, origin != start))
        if explicit:
            consumed_labels.add(tail)
    return candidates, consumed_labels


def _iter_reference_locations(masked: str, definitions: dict[str, str]):
    """Yield one-based locations for bounded balanced reference-link uses.

    Link text can contain balanced brackets; reference *labels* remain flat.
    One pass pairs delimiters, and prefix counts avoid rescanning deep text.
    """
    for lineno, raw_line in enumerate(split_markdown_lines(masked), 1):
        line = raw_line.rstrip("\r\n")
        active = list(line)
        inline_image_alt = []
        inline_ordinary = []
        inline_destinations = []
        inline_candidates = []
        for origin, destination_start in _iter_inline_link_candidates(line):
            parsed = _parse_destination(line, destination_start)
            if parsed is None:
                continue
            _, end = parsed
            cursor = destination_start - 1
            while cursor >= 0 and line[cursor] in MARKDOWN_WHITESPACE:
                cursor -= 1
            close = cursor - 1
            inline_candidates.append(
                (origin, destination_start, close, end, line[origin] == "!")
            )

        # Only *surviving* inline destinations are literal. A syntactically
        # parseable outer link with a successful nested ordinary link is not
        # live; its destination-looking tail may contain real references.
        # Apply the same image exemptions and ordinary nesting precedence as
        # the inline-location pass before blanking any reference-use source.
        image_alts = _interval_coverage(
            (origin + 2, close)
            for origin, _, close, _, image in inline_candidates if image
        )
        image_dests = _interval_coverage(
            (close + 1, end)
            for origin, _, close, end, image in inline_candidates
            if image and not _interval_contains(image_alts, origin)
        )
        ordinary_origins = sorted(
            origin for origin, _, _, _, image in inline_candidates
            if not image and not _interval_contains(image_alts, origin)
            and not _interval_contains(image_dests, origin)
        )
        # A nested live reference also invalidates an enclosing ordinary
        # inline link. Discover it from link text BEFORE masking destinations;
        # otherwise the outer link's now-literal destination can lose real
        # references. Ignore reference-looking text in image alt/destinations.
        raw_candidates, raw_labels = _balanced_reference_candidates(line, definitions)
        raw_ref_image_spans = _interval_coverage(
            (origin + 2, close)
            for origin, _, close, _, _, image in raw_candidates if image
        )
        raw_reference_starts = sorted(
            start for origin, start, _, _, _, image in raw_candidates
            if not image and start not in raw_labels
            and not _interval_contains(image_alts, origin)
            and not _interval_contains(image_dests, origin)
            and not _interval_contains(raw_ref_image_spans, origin)
        )
        for origin, destination_start, close, end, image in inline_candidates:
            if (_interval_contains(image_alts, origin)
                    or _interval_contains(image_dests, origin)):
                continue
            if not image:
                nested = bisect_right(ordinary_origins, origin)
                if (nested < len(ordinary_origins)
                        and ordinary_origins[nested] < close):
                    continue
                nested_reference = bisect_right(raw_reference_starts, origin)
                if (nested_reference < len(raw_reference_starts)
                        and raw_reference_starts[nested_reference] < close):
                    continue
                inline_ordinary.append(origin)
            inline_destinations.append((destination_start, end))
            for index in range(destination_start, min(end, len(active))):
                active[index] = " "
            if image:
                inline_image_alt.append((origin + 2, close))
        for start, end in inline_image_alt:
            for index in range(start, end):
                active[index] = " "

        visible = "".join(active)
        candidates, consumed_labels = _balanced_reference_candidates(visible, definitions)

        # GFM allows image references inside ordinary links, but not a live
        # ordinary reference link inside another ordinary reference link.
        image_spans = _interval_coverage(
            (origin + 2, close)
            for origin, _, close, _, _, image in candidates if image
        )
        # Link kinds share nesting precedence: an inline ordinary link
        # invalidates a surrounding reference link, but image alt text and
        # destinations cannot introduce live nested links.
        inline_destination_spans = _interval_coverage(inline_destinations)
        inline_alt_spans = _interval_coverage(inline_image_alt)
        ordinary_starts = sorted(
            [
                start for origin, start, _, _, _, image in candidates
                if not image and start not in consumed_labels
                and not _interval_contains(image_spans, origin)
            ] + [
                origin for origin in inline_ordinary
                if not _interval_contains(image_spans, origin)
                and not _interval_contains(inline_alt_spans, origin)
                and not _interval_contains(inline_destination_spans, origin)
            ]
        )
        survivors = []
        for candidate in candidates:
            origin, start, close, _, _, image = candidate
            if _interval_contains(image_spans, origin):
                continue
            if not image:
                inner = bisect_right(ordinary_starts, start)
                if inner < len(ordinary_starts) and ordinary_starts[inner] < close:
                    continue
            survivors.append(candidate)

        # A live full reference consumes its second [label] token. When an
        # outer reference loses to a nested link, its trailing [label] may
        # instead become an independent shortcut reference.
        live_labels = {
            label_start for _, _, _, label_start, _, _ in survivors
            if label_start is not None
        }
        for origin, start, _, _, destination, _ in survivors:
            if start not in live_labels:
                yield lineno, origin + 1, destination


def _iter_reference_uses(masked: str, definitions: dict[str, str]):
    """Retain the existing (line, destination) private helper contract."""
    for lineno, _, destination in _iter_reference_locations(masked, definitions):
        yield lineno, destination


def _interval_coverage(intervals):
    """Index half-open source spans for bounded O(log n) containment tests."""
    starts = []
    furthest_ends = []
    furthest = -1
    for start, end in sorted(intervals):
        starts.append(start)
        furthest = max(furthest, end)
        furthest_ends.append(furthest)
    return starts, furthest_ends


def _interval_contains(index, position):
    starts, furthest_ends = index
    previous = bisect_right(starts, position) - 1
    return previous >= 0 and furthest_ends[previous] > position


def read_markdown_source(path: Path) -> str:
    """Read a single-linked regular Markdown file; reject aliases before opening.

    These checks assume a stable checkout, not a concurrently hostile filesystem.
    Both link checkers share this boundary, including HTML fragment targets.
    """
    info = os.lstat(path)
    if (_is_redirect(info) or not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1):
        raise OSError("Markdown source is not a single-linked regular file")
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(path, flags), "r", encoding="utf-8") as source:
        opened = os.fstat(source.fileno())
        if not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1:
            raise OSError("Markdown source changed to an unsafe file")
        return source.read()


def iter_markdown_locations(path: Path):
    """Yield link-use source anchors without changing the legacy checker.

    Columns count Unicode code points in the decoded Markdown line, starting
    with one. These are not UTF-8 byte offsets or decoded destination offsets.
    """
    text = read_markdown_source(path)
    masked = _mask_markdown_code(text)
    definitions, visible = _extract_reference_definitions(masked)

    # The masking and definition pass keep source offsets intact. A single
    # index supports out-of-order nested links and the legacy destination line.
    line_starts = [0]
    line_starts.extend(match.end() for match in re.finditer("\n", visible))
    reference_uses = list(_iter_reference_locations(visible, definitions))
    reference_link_offsets = sorted(
        line_starts[line - 1] + column - 1
        for line, column, _ in reference_uses
        if visible[line_starts[line - 1] + column - 1] != "!"
    )

    # Reference-style image alt text is literal as well. Derive its spans
    # from surviving image uses, not merely image-shaped source candidates:
    # an unresolved image must not hide ordinary links in literal text.
    reference_image_uses = {}
    for line, column, destination in reference_uses:
        source_offset = line_starts[line - 1] + column - 1
        if visible[source_offset] == "!":
            reference_image_uses.setdefault(line, set()).add(
                (column - 1, destination)
            )
    reference_image_alt_regions = []
    if reference_image_uses:
        for line, raw_line in enumerate(split_markdown_lines(visible), 1):
            if line not in reference_image_uses:
                continue
            candidates_for_line, _ = _balanced_reference_candidates(
                raw_line.rstrip("\r\n"), definitions
            )
            for origin, start, close, _, destination, image in candidates_for_line:
                if image and (origin, destination) in reference_image_uses[line]:
                    offset = line_starts[line - 1]
                    reference_image_alt_regions.append(
                        (offset + start + 1, offset + close)
                    )
    reference_image_alt_spans = _interval_coverage(reference_image_alt_regions)
    block_start = 0
    separators = list(BLANK_LINE_RE.finditer(visible))
    for separator in separators + [None]:
        block_end = separator.start() if separator is not None else len(visible)
        block = visible[block_start:block_end]

        # Parse candidates once and track the end of their link text and
        # destination so nested source syntax can be resolved without recursion.
        candidates = []
        for origin, position in _iter_inline_link_candidates(block):
            # The image-alt case is shared by inline and reference images.
            # Filter before precedence/masking so fake nested links cannot
            # suppress legitimate links outside the image.
            if _interval_contains(reference_image_alt_spans, block_start + origin):
                continue
            parsed = _parse_destination(block, position)
            if parsed is None:
                continue
            destination, end = parsed
            opener = position - 1
            while opener >= 0 and block[opener] in MARKDOWN_WHITESPACE:
                opener -= 1
            close = opener - 1
            candidates.append(
                (origin, position, close, end, destination, block[origin] == "!")
            )

        # Image alt text is literal even if it contains link-like syntax.
        # Decide ordinary-link precedence *before* indexing destinations:
        # a discarded outer link has no live destination, so its trailing
        # destination-looking text must not mask independently valid links.
        image_text_spans = _interval_coverage(
            (origin + 1, close)
            for origin, _, close, _, _, image in candidates if image
        )
        # An image destination is literal syntax, not link text. Exclude
        # apparent ordinary links within it *before* nesting precedence:
        # otherwise a fake link inside the image destination can incorrectly
        # suppress the enclosing live ordinary link.
        image_destination_spans = _interval_coverage(
            (close + 1, end)
            for origin, _, close, end, _, image in candidates
            if image and not _interval_contains(image_text_spans, origin)
        )
        ordinary_opens = sorted(
            origin for origin, _, _, _, _, image in candidates
            if not image
            and not _interval_contains(image_text_spans, origin)
            and not _interval_contains(image_destination_spans, origin)
        )
        suppressed_ordinary = set()
        for origin, _, close, _, _, image in candidates:
            if (image or _interval_contains(image_text_spans, origin)
                    or _interval_contains(image_destination_spans, origin)):
                continue
            next_link = bisect_right(ordinary_opens, origin)
            if (next_link < len(ordinary_opens)
                    and ordinary_opens[next_link] < close):
                # GFM forbids an ordinary link containing a successful
                # ordinary inner link, but permits images in its link text.
                suppressed_ordinary.add(origin)

        destination_spans = _interval_coverage(
            (close + 1, end)
            for origin, _, close, end, _, image in candidates
            if (image or origin not in suppressed_ordinary)
            and not _interval_contains(image_text_spans, origin)
            and not _interval_contains(image_destination_spans, origin)
        )
        for origin, position, close, _, destination, image in candidates:
            if (_interval_contains(destination_spans, origin)
                    or _interval_contains(image_text_spans, origin)
                    or (not image and origin in suppressed_ordinary)):
                continue
            if not image:
                # A valid reference link nested in inline link text wins,
                # just as a nested inline link wins over an outer reference.
                inner = bisect_right(reference_link_offsets, block_start + origin)
                if (inner < len(reference_link_offsets)
                        and reference_link_offsets[inner] < block_start + close):
                    continue
            source_offset = block_start + origin
            source_line = bisect_right(line_starts, source_offset)
            source_column = source_offset - line_starts[source_line - 1] + 1
            diagnostic_line = bisect_right(line_starts, block_start + position)
            yield MarkdownLinkLocation(
                source_line, source_column, destination, diagnostic_line
            )

        if separator is None:
            break
        block_start = separator.end()

    for lineno, column, destination in reference_uses:
        yield MarkdownLinkLocation(lineno, column, destination, lineno)


def iter_markdown_destinations(path: Path):
    """Yield legacy (diagnostic line, destination) pairs.

    For opt-in source-character line/column anchors at the link-use opener,
    use iter_markdown_locations instead. No default CLI output has changed.
    """
    for link in iter_markdown_locations(path):
        yield link.diagnostic_line, link.destination


def _is_redirect(info: os.stat_result) -> bool:
    """Return True for a symbolic link or an NTFS junction, which lstat does not follow."""
    return (stat.S_ISLNK(info.st_mode)
            or getattr(info, "st_reparse_tag", 0) == JUNCTION_REPARSE_TAG)


def _split_parts(text: str, separators: str) -> list[str]:
    return [part for part in re.split(f"[{re.escape(separators)}]", text)
            if part not in ("", ".")]


def _parts_under(root: str, absolute: str, windows: bool):
    """Return ``(True, parts)`` when ``absolute`` names a path under ``root``, else None."""
    separators = "\\/" if windows else "/"
    base = root.rstrip(separators)
    head, rest = absolute[:len(base)], absolute[len(base):]
    if windows:
        same = head.replace("/", "\\").lower() == base.replace("/", "\\").lower()
    else:
        same = head == base
    if not same or (rest and rest[0] not in separators):
        return None
    return True, _split_parts(rest, separators)


def link_target_parts(root: str, target: str, windows: bool = os.name == "nt"):
    """Classify a symbolic link or junction target by its text alone.

    Return ``(from_root, parts)``: the components to follow next, either from the
    repository root or from the link's own directory. Return None for a target
    outside ``root``, including another drive, a UNC network share or a device.
    Such a target is reported, never opened.
    """
    if not windows:
        if target.startswith("/"):
            return _parts_under(root, target, windows)
        return False, _split_parts(target, "/")
    if target.startswith("\\\\?\\") and not target.upper().startswith("\\\\?\\UNC\\"):
        target = target[4:]  # Win32 long-path prefix in front of a drive path
    anchor = PureWindowsPath(target)
    if not anchor.drive and not anchor.root:
        return False, _split_parts(target, "\\/")
    if anchor.drive.startswith(("\\", "/")) or not (anchor.drive and anchor.root):
        return None  # UNC share, device, drive-relative or current-drive path
    return _parts_under(root, target, windows)


def _entry_names(directory: Path, names: dict | None):
    """Return the exact names in ``directory`` (None if unreadable), cached in ``names``."""
    key = os.fspath(directory)
    if names is not None and key in names:
        return names[key]
    try:
        with os.scandir(directory) as entries:
            found = frozenset(entry.name for entry in entries)
    except OSError:
        found = None
    if names is not None:
        names[key] = found
    return found


def _non_portable_reason(path: str):
    """Return why a decoded destination path would not work everywhere, or None.

    Checked as text before any filesystem call: on Windows a backslash or a drive
    prefix turns a "relative" path into another drive, a UNC network share or a
    device, and the other cases name a file Windows cannot check out or opens as
    something else. None of them works in GitHub's rendering of the file either.
    """
    if "\\" in path:
        return "backslash"
    for part in path.split("/"):
        if part in ("", ".", ".."):
            continue
        if ":" in part:
            return "drive letter or colon"
        if part.endswith((".", " ")):
            return "trailing dot or space"
        if WINDOWS_RESERVED_NAME_RE.match(part):
            return "Windows reserved name"
    return None


def _follow_within_root(root: Path, parts, names: dict | None = None):
    """Follow root-relative ``parts`` like the filesystem would, without leaving ``root``.

    Return (path, None) or (None, error). Every filesystem call is an lstat,
    readlink or directory listing of an entry already known to be inside
    ``root``: link targets are checked as text before they are followed. Each
    name must match its directory entry exactly, as on a case-sensitive file
    system. Once an entry is missing, the remaining parts are joined lexically
    and the returned path does not exist. ``names`` caches directory listings.
    """
    pending = list(parts)
    current = root
    hops = 0
    missing = False
    while pending:
        part = pending.pop(0)
        if part == "..":
            if current == root:
                return None, ESCAPES_ROOT
            current = current.parent
            continue
        if os.name == "nt" and DRIVE_PREFIX_RE.match(part):
            return None, ESCAPES_ROOT
        candidate = current / part
        if missing:
            current = candidate
            continue
        listing = _entry_names(current, names)
        if listing is not None and part not in listing:
            folded = part.casefold()
            if any(name.casefold() == folded for name in listing):
                return None, CASE_MISMATCH
            missing = True
            current = candidate
            continue
        try:
            info = os.lstat(candidate)
        except (OSError, ValueError):
            missing = True
            current = candidate
            continue
        if not _is_redirect(info):
            current = candidate
            continue
        hops += 1
        if hops > MAX_LINK_HOPS:
            return None, "too many levels of symbolic links"
        try:
            target = os.readlink(candidate)
        except (OSError, ValueError):
            return None, "cannot read symbolic link"
        followed = link_target_parts(str(root), target)
        if followed is None:
            return None, ESCAPES_ROOT
        from_root, target_parts = followed
        if from_root:
            current = root
        pending[:0] = target_parts
    return current, None


def resolve_markdown_source(root: Path, path: Path, names: dict | None = None):
    """Return (real_path, None) for a Markdown file found under ``root``, or (None, error).

    ``root`` must already be resolved. The error is ESCAPES_ROOT when the file or a
    link on its way points outside ``root``.
    """
    resolved, error = _follow_within_root(root, path.relative_to(root).parts, names)
    if error:
        return None, error
    if not resolved.is_file():
        return None, "cannot resolve"
    return resolved, None


def resolve_local_destination(root: Path, source: Path, destination: str,
                              names: dict | None = None):
    """Return (resolved_path, error) or (None, None) when destination is out of scope.

    Pass the same ``names`` dict for every call in one scan to reuse directory listings.
    """
    if not destination:
        return None, None

    destination = _decode_character_references(destination)
    if destination.startswith("#"):
        return None, None

    try:
        parsed = urlsplit(destination)
    except ValueError:
        # Malformed remote URL authorities are out of scope for local-link checks.
        # In particular, unmatched IPv6 brackets must not abort the scan.
        return None, None
    if parsed.scheme or parsed.netloc:
        return None, None

    raw_path = unquote(parsed.path)
    if not raw_path:
        return None, None
    if "\x00" in raw_path:
        return None, "invalid relative destination"
    reason = _non_portable_reason(raw_path)
    if reason:
        return None, f"non-portable destination ({reason})"

    root = root.resolve()
    if raw_path.startswith("/"):
        base = ()
    else:
        try:
            base = source.parent.relative_to(root).parts
        except ValueError:
            return None, ESCAPES_ROOT
    return _follow_within_root(root, [*base, *_split_parts(raw_path, "/")], names)


def normalize_exclude(pattern: str) -> str:
    """Return a root-relative POSIX glob without surrounding space, ``./`` or trailing ``/``."""
    pattern = pattern.strip().replace("\\", "/")
    while pattern.startswith("./"):
        pattern = pattern[2:]
    return pattern.rstrip("/")


def iter_markdown_files(root: Path, exclude=(), *,
                        inventory_errors: list[str] | None = None) -> list[Path]:
    """Sorted Markdown sources under root, without skipped or excluded paths.

    Each ``exclude`` glob is matched case-sensitively against root-relative POSIX
    paths of directories and files; a matching directory is not descended into.
    Excluded files can still be link destinations.

    Symbolic links and junctions are never followed here, not even to ask whether
    they point at a directory. A link named ``*.md`` or ``*.markdown`` is listed, and
    ``resolve_markdown_source`` decides where it leads.

    Report directory and entry inspection failures instead of silently omitting
    sources. Without a diagnostic collector, an incomplete inventory raises.
    """
    patterns = [pattern for pattern in map(normalize_exclude, exclude) if pattern]

    def excluded(relative: str) -> bool:
        return any(fnmatch.fnmatchcase(relative, pattern) for pattern in patterns)

    found = []
    pending = [root]
    errors = []
    while pending:
        directory = pending.pop()
        relative_dir = directory.relative_to(root).as_posix()
        prefix = "" if relative_dir == "." else f"{relative_dir}/"
        try:
            with os.scandir(directory) as entries:
                names = [entry.name for entry in entries]
        except OSError:
            errors.append(f"{relative_dir}: cannot inventory Markdown sources")
            continue
        for name in names:
            relative = prefix + name
            if name in SKIPPED_DIRECTORIES or excluded(relative):
                continue
            try:
                # os.lstat, unlike DirEntry, reports junction reparse tags on every version.
                info = os.lstat(directory / name)
            except OSError:
                errors.append(f"{relative}: cannot inspect entry for Markdown inventory")
                continue
            if stat.S_ISDIR(info.st_mode) and not _is_redirect(info):
                pending.append(directory / name)
            elif fnmatch.fnmatch(name, "*.md") or fnmatch.fnmatch(name, "*.markdown"):
                found.append(directory / name)
    if errors:
        if inventory_errors is None:
            raise OSError("Markdown source inventory incomplete")
        inventory_errors.extend(sorted(errors))
    return sorted(found)


def add_exclude_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="GLOB",
        help="skip Markdown sources whose root-relative path or parent directory matches "
             "(repeatable); .git and node_modules are always skipped",
    )


def check_repo(root: Path, exclude=(), *, require_complete_inventory: bool = False,
               require_complete_reads: bool = False):
    """Return (errors, checked_destinations, markdown_files).

    Strict inventory mode raises on omitted sources rather than returning a
    partial scan. Strict read mode raises on read/decoding failures, including
    required anchor targets where applicable. The standalone CLI keeps its
    detailed diagnostic behavior.
    """
    root = root.resolve()
    errors = []
    checked = 0
    markdown_files = 0
    names: dict = {}

    for path in iter_markdown_files(root, exclude,
            inventory_errors=None if require_complete_inventory else errors):
        markdown_files += 1
        relative_source = path.relative_to(root).as_posix()
        source_target, error = resolve_markdown_source(root, path, names)
        if error == ESCAPES_ROOT:
            errors.append(f"{relative_source}: Markdown source escapes repository root")
            continue
        if error:
            errors.append(f"{relative_source}: cannot resolve Markdown source")
            continue

        try:
            for lineno, destination in iter_markdown_destinations(source_target):
                resolved, error = resolve_local_destination(root, path, destination, names)
                if resolved is None and error is None:
                    continue
                checked += 1
                if error:
                    errors.append(f"{relative_source}:{lineno}: {error}: {destination!r}")
                elif not resolved.exists():
                    errors.append(
                        f"{relative_source}:{lineno}: missing relative destination: {destination!r}"
                    )
        except UnicodeDecodeError as exc:
            if require_complete_reads:
                raise
            errors.append(f"{relative_source}: invalid UTF-8 Markdown: {exc}")
        except OSError:
            if require_complete_reads:
                raise
            errors.append(f"{relative_source}: cannot read Markdown source")

    return errors, checked, markdown_files


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Check repository-owned relative Markdown link and image destinations."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path("."),
        help="repository root to scan (default: current directory)",
    )
    add_exclude_argument(parser)
    args = parser.parse_args(argv)

    root = args.root.resolve()
    if not root.is_dir():
        parser.error(f"root is not a directory: {root}")

    errors, checked, markdown_files = check_repo(root, args.exclude)
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        print(
            f"ERROR: {len(errors)} broken relative Markdown destination(s) "
            f"across {markdown_files} Markdown file(s)",
            file=sys.stderr,
        )
        return 1

    print(
        f"OK: checked {checked} relative Markdown destination(s) "
        f"across {markdown_files} Markdown file(s)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
