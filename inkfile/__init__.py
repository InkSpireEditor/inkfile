"""Reads, writes and checks `.ink` files: plain text in named sections.

    ===== ink:meta
    title: Example Title
    ===== ink:body
    The main text.

`parse` reads a file's text into a `Document`, `render` and `render_with` write one back,
and `check` reports what is wrong with one. `read_keyed`, `render_keyed` and `short_hash`
are for a section that records something about parts of the body, each under a hash.

What a section or a header key means is left to the program using this package: it names
the ones it knows when it calls `check`, and every other one is kept as it was read.
"""

from __future__ import annotations

from .checks import ERROR, WARNING, KeyCheck, Problem, check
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
    "MAX_HEADER_CHARACTERS",
    "MAX_NAME_LENGTH",
    "NAME_CHARACTERS",
    "SECTION_BODY",
    "SECTION_META",
    "SUFFIX",
    "WARNING",
    "Document",
    "KeyCheck",
    "Problem",
    "check",
    "dump_yaml",
    "fence_line",
    "parse",
    "read_header",
    "read_keyed",
    "render",
    "render_keyed",
    "render_with",
    "section_name",
    "short_hash",
    "split_lines",
]
