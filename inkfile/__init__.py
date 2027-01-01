"""Reads, writes and checks `.ink` files: plain text in named sections.

    ===== ink:meta
    title: Example Title
    ===== ink:body
    The main text.

`parse` reads a file's text into a `Document`, `render` and `render_with` write one back,
and `check` reports what is wrong with one. `read_keyed`, `render_keyed` and `short_hash`
are for a section that records something about parts of the body, each under a hash. The
functions of `markers` keep such a record with its line when the line is edited by hand.

What a section or a header key means is left to the program using this package: it names
the ones it knows when it calls `check`, and every other one is kept as it was read.
"""

from __future__ import annotations

from .checks import KeyCheck, check
from .document import (
    MAX_HEADER_CHARACTERS,
    Document,
    dump_yaml,
    parse,
    read_header,
    render,
    render_with,
)
from .keyed import HASH_LENGTH, read_keyed, render_keyed, short_hash
from .markers import (
    MARKER_PREFIX,
    MARKERS_KEY,
    MIN_MARKER_LENGTH,
    MarkedBody,
    MarkedItem,
    Matches,
    add_marker,
    has_markers,
    make_markers,
    match_markers,
    quote_text,
    read_markers,
    unquote_text,
)
from .problems import ERROR, WARNING, Problem
from .sections import (
    FENCE,
    FENCE_PREFIX,
    MAX_NAME_LENGTH,
    NAME_CHARACTERS,
    SECTION_BODY,
    SECTION_META,
    SUFFIX,
    fence_line,
    section_name,
    split_lines,
)

__all__ = [
    "ERROR",
    "FENCE",
    "FENCE_PREFIX",
    "HASH_LENGTH",
    "MARKERS_KEY",
    "MARKER_PREFIX",
    "MAX_HEADER_CHARACTERS",
    "MAX_NAME_LENGTH",
    "MIN_MARKER_LENGTH",
    "NAME_CHARACTERS",
    "SECTION_BODY",
    "SECTION_META",
    "SUFFIX",
    "WARNING",
    "Document",
    "KeyCheck",
    "MarkedBody",
    "MarkedItem",
    "Matches",
    "Problem",
    "add_marker",
    "check",
    "dump_yaml",
    "fence_line",
    "has_markers",
    "make_markers",
    "match_markers",
    "parse",
    "quote_text",
    "read_header",
    "read_keyed",
    "read_markers",
    "render",
    "render_keyed",
    "render_with",
    "section_name",
    "short_hash",
    "split_lines",
    "unquote_text",
]
