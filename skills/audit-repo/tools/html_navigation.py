#!/usr/bin/env python3
"""Check local HTML links/assets and section fragments in repository Markdown.

Offline companion to docs_links.py. This is a bounded source check, not a
complete GitHub-Flavored Markdown renderer or a network accessibility audit.
"""
from __future__ import annotations

import argparse
from html import unescape
import importlib.util
from html.parser import HTMLParser
from pathlib import Path
import re
import sys
import unicodedata
from urllib.parse import unquote, urlsplit

try:
    from . import docs_links
except ImportError:
    # Direct invocation. Load the sibling by path: `python -I` drops the script's
    # directory from sys.path, so a plain `import docs_links` would fail there.
    _SIBLING = Path(__file__).resolve().with_name("docs_links.py")
    docs_links = sys.modules.get("docs_links")
    if docs_links is None or Path(getattr(docs_links, "__file__", "")).resolve() != _SIBLING:
        _spec = importlib.util.spec_from_file_location("docs_links", _SIBLING)
        assert _spec is not None and _spec.loader is not None
        docs_links = importlib.util.module_from_spec(_spec)
        sys.modules["docs_links"] = docs_links
        # -I alone does not suppress sibling .pyc writes on first use.
        _prior_bytecode = sys.dont_write_bytecode
        sys.dont_write_bytecode = True
        try:
            _spec.loader.exec_module(docs_links)
        except Exception:
            sys.modules.pop("docs_links", None)
            raise
        finally:
            sys.dont_write_bytecode = _prior_bytecode

HEADING = re.compile(r"^ {0,3}#{1,6}(?:[ \t]+|$)(.*)$")
SETEXT_UNDERLINE = re.compile(r"^ {0,3}(?:=+|-{2,})[ \t]*$")
REFERENCE_DEFINITION = re.compile(r"^\[[^\]]+\]:")
LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")
IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
TAG = re.compile(r"<[^>]+>")
# Backslash-escaped ASCII punctuation is set aside in a private-use range while links,
# tags and emphasis are removed, then restored as the literal character.
ESCAPED_PUNCTUATION = re.compile(r"\\([!-/:-@\[-`{-~])")
ESCAPE_BASE = 0xE000
SET_ASIDE = re.compile("[\uE021-\uE07E]")
# An underscore run opens emphasis only when not preceded by a letter or digit,
# and closes it only when not followed by one, so snake_case stays intact.
UNDERSCORE_EMPHASIS = re.compile(r"(?<![^\W_])(_+)(?=\S)(.+?)(?<=\S)\1(?![^\W_])")
CLOSING_HASHES = re.compile(r"(?:^|[ \t]+)#+[ \t]*$")


def srcset_urls(value: str) -> list[str]:
    """Collect srcset candidate URLs without splitting commas inside data URLs.

    This scans the HTML candidate boundaries (URL, optional descriptor, comma),
    but intentionally does not validate descriptors or image capabilities.
    """
    urls: list[str] = []
    index = 0
    while index < len(value):
        while index < len(value) and (value[index].isspace() or value[index] == ","):
            index += 1
        start = index
        while index < len(value) and not value[index].isspace():
            index += 1
        url = value[start:index]
        if not url:
            break
        end_of_candidate = url.endswith(",")
        url = url.rstrip(",")
        if url:
            urls.append(url)
        if end_of_candidate:
            continue
        # Skip descriptors through the next candidate delimiter. A comma within
        # CSS-style parentheses is not a descriptor separator.
        nesting = 0
        while index < len(value):
            char = value[index]
            if char == "(":
                nesting += 1
            elif char == ")" and nesting:
                nesting -= 1
            elif char == "," and not nesting:
                index += 1
                break
            index += 1
    return urls


# Local URL-bearing HTML attributes inspected in active Markdown blocks.
# This is not a browser renderer or GitHub's HTML sanitizer.
HTML_URL_ATTRIBUTES = {
    "a": ("href",),
    "img": ("src", "srcset"),
    "source": ("src", "srcset"),
    "video": ("src", "poster"),
    "audio": ("src",),
    "track": ("src",),
}


class MarkupReferences(HTMLParser):
    """Collect active HTML destinations and explicit IDs with source lines."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.refs: list[tuple[int, str, str]] = []
        self.ids: set[str] = set()
        self.anchor_lines: dict[str, int] = {}
        self.duplicate_anchors: list[tuple[int, str, int]] = []
        self.images_without_alt: list[int] = []
        self.duplicate_attributes: list[tuple[int, str, str]] = []
        self.empty_url_attributes: list[tuple[int, str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        # HTML's parser retains the first attribute of a repeated name, whereas
        # dict(attrs) retains the last. Follow the browser and report relevant
        # malformed duplicates so they cannot disguise a broken link or alt.
        attributes: dict[str, str | None] = {}
        for attribute, value in attrs:
            if attribute in attributes:
                if (attribute in {"href", "src", "srcset", "poster", "alt", "id", "name", "role"}
                        or attribute.startswith("aria-")):
                    self.duplicate_attributes.append((self.getpos()[0], tag, attribute))
                continue
            attributes[attribute] = value
        if tag == "img" and "alt" not in attributes:
            self.images_without_alt.append(self.getpos()[0])
        identifier = attributes.get("id")
        named_anchor = attributes.get("name") if tag == "a" else None
        # An id and legacy name on the same element can denote one location.
        # Only distinct elements with the same explicit anchor are ambiguous.
        for anchor in dict.fromkeys((identifier, named_anchor)):
            if not anchor:
                continue
            line = self.getpos()[0]
            if anchor in self.anchor_lines:
                self.duplicate_anchors.append((line, anchor, self.anchor_lines[anchor]))
            else:
                self.anchor_lines[anchor] = line
            self.ids.add(anchor)
        for attribute in HTML_URL_ATTRIBUTES.get(tag, ()):
            value = attributes.get(attribute)
            # Explicitly empty media sources are invalid even though there is
            # no path for the offline destination resolver to inspect.
            # Missing src is different: video/audio and img with srcset may
            # legitimately omit it. Empty href and optional poster are not
            # treated as broken media URLs.
            if attribute in ("src", "srcset") and attribute in attributes and (
                value is None or not value.strip()
            ):
                self.empty_url_attributes.append((self.getpos()[0], tag, attribute))
                continue
            if not value:
                continue
            if attribute == "srcset":
                # Do not split on every comma: data: URLs contain literal commas.
                # A remote/data candidate must not hide a later local asset.
                for candidate in srcset_urls(value):
                    self.refs.append((self.getpos()[0], tag, candidate))
            else:
                self.refs.append((self.getpos()[0], tag, value))

    handle_startendtag = handle_starttag


def mask_escaped_html_openers(markdown: str) -> str:
    """Prevent Markdown backslash-escaped `<` from becoming live HTML.

    The existing code-region masker preserves line numbers; preserve them here too.
    An even-length run of preceding backslashes does not escape `<`.
    """
    chars = list(markdown)
    for index, char in enumerate(markdown):
        if char == "<" and docs_links._is_backslash_escaped(markdown, index):
            chars[index] = " "
    return "".join(chars)


def _lines(text: str) -> list[str]:
    return [line.rstrip("\r\n") for line in docs_links.split_markdown_lines(text)]


def _heading_segments(label: str) -> list[tuple[bool, str]]:
    """Split heading text into (is_code, text) parts at paired equal-length backtick runs."""
    segments: list[tuple[bool, str]] = []
    cursor = plain_start = 0
    while cursor < len(label):
        if label[cursor] != "`":
            cursor += 1
            continue
        opening_end = cursor
        while opening_end < len(label) and label[opening_end] == "`":
            opening_end += 1
        if docs_links._is_backslash_escaped(label, cursor):
            cursor = opening_end
            continue
        length = opening_end - cursor
        search = opening_end
        while True:
            close = label.find("`", search)
            if close == -1:
                cursor = opening_end
                break
            closing_end = close
            while closing_end < len(label) and label[closing_end] == "`":
                closing_end += 1
            if closing_end - close == length:
                code = label[opening_end:close]
                if len(code) > 2 and code[0] == code[-1] == " " and code.strip():
                    code = code[1:-1]
                segments.append((False, label[plain_start:cursor]))
                segments.append((True, code))
                cursor = plain_start = closing_end
                break
            search = closing_end
    segments.append((False, label[plain_start:]))
    return segments


def _rendered_text(markdown: str) -> str:
    """Approximate the visible text GitHub renders for non-code heading Markdown."""
    text = ESCAPED_PUNCTUATION.sub(lambda m: chr(ESCAPE_BASE + ord(m.group(1))), markdown)
    text = IMAGE.sub("", text)  # an image contributes no text, not even its alt
    text = LINK.sub(r"\1", text)
    text = TAG.sub("", text)  # tags and comments first, then entities
    previous = None
    while previous != text:
        previous, text = text, UNDERSCORE_EMPHASIS.sub(r"\2", text)
    text = SET_ASIDE.sub(lambda m: chr(ord(m.group()) - ESCAPE_BASE), text)
    return unescape(text)


def github_heading_slug(label: str) -> str:
    """Return the anchor GitHub generates for ATX heading text, before duplicate suffixes.

    GitHub lowercases the rendered text, removes every character that is not a
    letter, mark, decimal digit, connector punctuation, hyphen or space, and turns
    each space into a hyphen. Code-span text counts literally; images, tags and
    emphasis markers do not.
    """
    text = "".join(part if is_code else _rendered_text(part)
                   for is_code, part in _heading_segments(label))
    return "".join(char for char in text.lower() if _kept_in_slug(char)).replace(" ", "-")


def _kept_in_slug(char: str) -> bool:
    """Approximate the \\p{Word} class GitHub's Ruby regex keeps, plus hyphen and space.

    \\p{Word} is Alphabetic, marks, decimal digits and connector punctuation. Python
    has no Alphabetic property, so letters, letter numbers and the enclosed Latin
    letters (circled and squared) stand in for it.
    """
    if char in "- ":
        return True
    category = unicodedata.category(char)
    return (category[0] in "LM" or category in ("Nd", "Nl", "Pc")
            or "Ⓐ" <= char <= "ⓩ"  # circled A-Z and a-z
            or any(start <= ord(char) < start + 26  # squared, negative circled, negative squared
                   for start in (0x1F130, 0x1F150, 0x1F170)))


def _plain_setext_line(line: str) -> bool:
    """Conservatively identify a top-level paragraph line, not a block opener."""
    columns, start = docs_links._leading_indent_columns(line)
    if columns > 3:
        return False
    body = line[start:]
    return bool(body.strip()) and not (
        docs_links._starts_nonparagraph_block(line)
        or docs_links._list_item_details(line) is not None
        or body.startswith("<")
        or REFERENCE_DEFINITION.match(body)
    )


def heading_ids(markdown_without_code: str, explicit_ids: set[str],
                original_markdown: str | None = None) -> set[str]:
    """Approximate GitHub ATX and simple top-level setext heading anchors.

    The masked copy excludes fenced/indented code; the original supplies inline
    Markdown for the slug. List/quote-lazy and HTML-block paragraphs are skipped
    rather than inventing anchors for content the checker cannot parse fully.
    """
    found = set(explicit_ids)
    used_heading_ids: set[str] = set()
    masked_lines = _lines(markdown_without_code)
    source_lines = _lines(original_markdown if original_markdown is not None
                          else markdown_without_code)
    paragraph_start: int | None = None
    lazy_container = False

    def add_heading(label: str) -> None:
        slug = github_heading_slug(label)
        if not slug:
            return
        candidate = slug
        suffix = 0
        while candidate in used_heading_ids:
            suffix += 1
            candidate = f"{slug}-{suffix}"
        used_heading_ids.add(candidate)
        found.add(candidate)

    for index, (line, source_line) in enumerate(
            zip(masked_lines, source_lines, strict=True)):
        if not line.strip():
            paragraph_start = None
            lazy_container = False
            continue

        match = HEADING.match(line)
        if match is not None:
            source_match = HEADING.match(source_line) or match
            label = CLOSING_HASHES.sub("", source_match.group(1).strip()).strip()
            add_heading(label)
            paragraph_start = None
            lazy_container = False
            continue

        if SETEXT_UNDERLINE.match(line):
            if paragraph_start is not None and not lazy_container:
                label = " ".join(part.strip() for part in
                                 source_lines[paragraph_start:index])
                add_heading(label)
            paragraph_start = None
            lazy_container = False
            continue

        if _plain_setext_line(line):
            if not lazy_container and paragraph_start is None:
                paragraph_start = index
            continue

        paragraph_start = None
        columns, start = docs_links._leading_indent_columns(line)
        body = line[start:] if columns <= 3 else ""
        lazy_container = bool(
            docs_links._list_item_details(line) is not None
            or docs_links.BLOCK_QUOTE_RE.match(body)
            or body.startswith("<")
        )
    return found


def check_repo(root: Path, exclude=(), *,
               require_complete_inventory: bool = False,
               require_complete_reads: bool = False) -> tuple[list[str], int, int]:
    """Return (errors, checked_local_destinations, Markdown files inspected).

    Strict inventory mode raises on omitted sources rather than returning a
    partial scan. Strict read mode raises on read/decoding failures, including
    required anchor targets where applicable. The standalone CLI keeps its
    detailed diagnostic behavior.
    """
    root = root.resolve()
    errors: list[str] = []
    checked = 0
    inspected = 0
    parsed_files: dict[Path, tuple[set[str], list[tuple[int, str, str]],
                                   list[int], list[tuple[int, str, str]],
                                   list[tuple[int, str, str]],
                                   list[tuple[int, str, int]]]] = {}
    names: dict = {}  # directory listings shared by every resolution in this scan

    def parse_document(path: Path) -> tuple[set[str], list[tuple[int, str, str]],
                                             list[int], list[tuple[int, str, str]],
                                             list[tuple[int, str, str]],
                                             list[tuple[int, str, int]]]:
        if path not in parsed_files:
            content = docs_links.read_markdown_source(path)
            # A type-6 HTML block is literal Markdown but its real <a>/<img>
            # elements still need destination, alt and duplicate-attribute checks.
            # Markdown backslash escapes apply outside raw HTML, but not
            # inside type-6 blocks. Mask escaped openers *before* restoring
            # raw HTML, so a literal backslash before <img> within a block
            # cannot hide the real HTML asset from the checker.
            markdown_masked = docs_links._mask_markdown_code(content)
            heading_masked = mask_escaped_html_openers(markdown_masked)
            raw_html_view = docs_links._mask_markdown_code(
                content, mask_type6=False)
            html_masked = "".join(
                raw if raw != markdown else escaped
                for markdown, raw, escaped in zip(
                    markdown_masked, raw_html_view, heading_masked, strict=True)
            )
            markup = MarkupReferences()
            markup.feed(html_masked)
            parsed_files[path] = (
                heading_ids(heading_masked, markup.ids, content),
                markup.refs, markup.images_without_alt,
                markup.duplicate_attributes, markup.empty_url_attributes,
                markup.duplicate_anchors,
            )
        return parsed_files[path]

    for source in docs_links.iter_markdown_files(root, exclude,
            inventory_errors=None if require_complete_inventory else errors):
        name = source.relative_to(root).as_posix()
        resolved_source, error = docs_links.resolve_markdown_source(root, source, names)
        if error:
            errors.append(f"{name}: invalid Markdown source location")
            continue
        inspected += 1
        try:
            (_, refs, images_without_alt, duplicate_attributes, empty_urls,
             duplicate_anchors) = parse_document(resolved_source)
        except (OSError, UnicodeError):
            if require_complete_reads:
                raise
            errors.append(f"{name}: cannot decode Markdown source")
            continue

        for line, tag, attribute in duplicate_attributes:
            errors.append(f"{name}:{line}: HTML {tag} duplicate {attribute} attribute")
        for line, tag, attribute in empty_urls:
            errors.append(f"{name}:{line}: HTML {tag} empty {attribute} attribute")

        for line, anchor, first_line in duplicate_anchors:
            errors.append(
                f"{name}:{line}: duplicate explicit HTML anchor {anchor!r} "
                f"(first at line {first_line})"
            )

        # Unlike alt="", omitting alt leaves a raw HTML image without a text
        # alternative. An empty alt is valid for purely decorative images;
        # semantic suitability still needs human review.
        for line in images_without_alt:
            errors.append(f'{name}:{line}: HTML img missing alt attribute')

        # HTML attributes and Markdown inline links share fragment validation.
        destinations = [(line, f"HTML {tag}", value) for line, tag, value in refs]
        destinations += [(line, "Markdown", value)
                         for line, value in docs_links.iter_markdown_destinations(resolved_source)]
        for line, kind, value in destinations:
            try:
                # HTMLParser has already decoded character references in attribute
                # values. Markdown destinations still need their one decoding pass.
                is_html = kind.startswith("HTML ")
                decoded = value if is_html else docs_links._decode_character_references(value)
                parsed = urlsplit(decoded)
            except ValueError:
                # Malformed remote URLs are outside the offline contract.
                continue
            if parsed.scheme or parsed.netloc:
                continue
            # The shared Markdown resolver decodes references once. Protect any
            # literal ampersand in an already-decoded HTML value at this boundary.
            resolver_value = value.replace("&", "&amp;") if is_html else value
            target, error = docs_links.resolve_local_destination(root, source, resolver_value, names)
            if target is None and error is None:
                if parsed.path:
                    continue
                target = resolved_source  # same-file #fragment link
            checked += 1
            if error:
                errors.append(f"{name}:{line}: {kind} {error}: {value!r}")
                continue
            assert target is not None
            if not target.is_file() and not target.is_dir():
                errors.append(f"{name}:{line}: missing {kind} destination: {value!r}")
                continue
            if parsed.fragment and target.suffix.lower() in {".md", ".markdown"}:
                # These dependency/metadata trees are not scanned by the source
                # inventory (or the MCP metadata preflight). Do not open their
                # contents via a fragment link, including through a file alias.
                if any(part in docs_links.SKIPPED_DIRECTORIES
                       for part in target.relative_to(root).parts[:-1]):
                    errors.append(
                        f"{name}:{line}: section anchor not checked in skipped directory: {value!r}"
                    )
                    continue
                try:
                    anchors, _, _, _, _, _ = parse_document(target)
                except (OSError, UnicodeError):
                    if require_complete_reads:
                        raise
                    errors.append(f"{name}:{line}: cannot read anchor target: {value!r}")
                    continue
                fragment = unquote(parsed.fragment)
                # A source anchor can itself start with the GitHub DOM prefix.
                # Try the literal fragment first; retain the legacy prefix alias.
                if fragment not in anchors and fragment.startswith("user-content-"):
                    fragment = fragment[len("user-content-"):]
                if fragment not in anchors:
                    errors.append(f"{name}:{line}: missing section anchor: {value!r}")

    return errors, checked, inspected


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."),
                        help="repository root to scan (default: current directory)")
    docs_links.add_exclude_argument(parser)
    args = parser.parse_args(argv)
    if not args.root.is_dir():
        parser.error("root must be an existing directory")
    errors, checked, inspected = check_repo(args.root, args.exclude)
    for error in errors:
        print(error, file=sys.stderr)
    if errors:
        print(f"ERROR: {len(errors)} local HTML/fragment issue(s)", file=sys.stderr)
        return 1
    print(f"OK: {checked} local HTML/fragment destinations across {inspected} Markdown files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
