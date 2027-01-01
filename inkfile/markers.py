"""Markers: the start of an entry's hash, written at the end of the body line it is about.

    ===== ink:meta
    markers: true
    ===== ink:body
    - Project
      - Goals ^7be4
    ===== ink:notes
    "7be48fc73f0ebe9c": {color: "blue"}

An entry kept under the hash of some text is no longer found by that hash once the text is
edited by hand. Its marker, still on the line, finds it. A program writes the markers anew
with each hash, so a marker always matches the entries it was written with.

What an item of the body is, and what is hashed, is up to the program. It writes a line with
`quote_text` and `add_marker`, using the markers `make_markers` gives. It reads the body with
`read_markers`, each item's text with `unquote_text`, and finds the entries with
`match_markers`.
"""

from __future__ import annotations

import json
import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field

from .keyed import HASH_LENGTH
from .problems import ERROR, WARNING, Problem
from .sections import split_lines

#: The header key that says, with the value `true`, that the body's lines can have markers.
MARKERS_KEY = "markers"

#: The character a marker starts with.
MARKER_PREFIX = "^"

#: How many characters of the hash a marker has at least.
MIN_MARKER_LENGTH = 4

#: The characters that separate a marker from the text before it, and can follow it.
_BLANK = " \t"

#: A marker, or a word of the text that looks like one.
_MARKER = re.compile(
    rf"(?:^|(?<=[{_BLANK}]))\^([0-9a-f]{{{MIN_MARKER_LENGTH},{HASH_LENGTH}}})(?=[{_BLANK}]|$)"
)
#: A double-quoted string, where a backslash keeps the quote after it from ending it.
_QUOTED = re.compile(r'"(?:[^"\\]|\\.)*"', re.DOTALL)
#: A whole hash, which is what a marker can be made from.
_HASH = re.compile(rf"[0-9a-f]{{{HASH_LENGTH}}}")


@dataclass(frozen=True)
class MarkedBody:
    """A body with its markers taken out."""

    #: The body, line for line, without the markers.
    text: str
    #: The marker of each line that had one, without its `^`, by line counted from 1.
    markers: dict[int, str] = field(default_factory=dict)


@dataclass(frozen=True)
class MarkedItem:
    """One item of the body, as `match_markers` needs it."""

    #: The hash the item has now, which its entry would be under if it had not changed.
    key: str
    #: The line the item is on, which a problem with its marker is reported on.
    line: int
    #: The marker on its line, without its `^`, or `None` if it has none.
    marker: str | None = None


@dataclass(frozen=True)
class Matches:
    """Which entry belongs to which item."""

    #: The key of each item's entry, or `None`, in the order the items were given.
    keys: list[str | None]
    #: The keys of the entries that belong to no item, in the order they were given.
    unmatched: list[str]
    #: A warning for each marker that does not say which entry it is for.
    problems: list[Problem]


def has_markers(metadata: Mapping) -> bool:
    """Whether a file whose header is `metadata` has markers: only if it says `true`."""
    return metadata.get(MARKERS_KEY) is True


def make_markers(keys: Collection[str]) -> dict[str, str]:
    """The marker for each of `keys`, without its `^`: the shortest start of the key, from
    `MIN_MARKER_LENGTH` characters, that no other key starts with.

    `keys` has to hold every key of the section, so that a marker leads to one entry only. A
    key that is not a hash gets no marker, but is still told apart from the ones that are.
    """
    ordered = sorted(set(keys))
    # Sorted, the key that shares the longest start with another is just before or after it.
    shared = [_shared_length(one, two) for one, two in zip(ordered, ordered[1:])]
    return {
        key: key[: max(MIN_MARKER_LENGTH, before + 1, after + 1)]
        for key, before, after in zip(ordered, [0, *shared], [*shared, 0])
        if _HASH.fullmatch(key)
    }


def _shared_length(one: str, two: str) -> int:
    """How many characters `one` and `two` both start with."""
    length = 0
    for left, right in zip(one, two):
        if left != right:
            break
        length += 1
    return length


def add_marker(line: str, marker: str) -> str:
    """`line`, given without its line ending, with `marker` at its end."""
    return f"{line} {MARKER_PREFIX}{marker}" if line else f"{MARKER_PREFIX}{marker}"


def _unquoted(text: str) -> str | None:
    """What the double-quoted string `text` holds, or `None` where `text` is not one."""
    if not _QUOTED.fullmatch(text):
        return None
    try:
        return json.loads(text, strict=False)
    except ValueError:
        return None


def _needs_quotes(text: str) -> bool:
    """Whether `text` holds a word that looks like a marker, or is itself a double-quoted
    string that `unquote_text` would take for one written by `quote_text`."""
    if _MARKER.search(text):
        return True
    value = _unquoted(text)
    return value is not None and _needs_quotes(value)


def quote_text(text: str) -> str:
    """`text` as it has to be written in a body with markers.

    That is unchanged, unless a word of it looks like a marker. It is then written as a
    double-quoted string with JSON's escapes, which YAML reads the same.
    """
    return json.dumps(text, ensure_ascii=False) if _needs_quotes(text) else text


def unquote_text(text: str) -> str:
    """The text `quote_text` wrote as `text`.

    Only a double-quoted string that had to be one is unquoted. Any other text in quotes
    keeps them, since nothing but a marker makes them necessary.
    """
    value = _unquoted(text)
    return value if value is not None and _needs_quotes(value) else text


def _find_markers(line: str) -> list[re.Match[str]]:
    """Each marker in `line` that is not inside a double-quoted string."""
    quoted = [match.span() for match in _QUOTED.finditer(line)]
    return [
        match
        for match in _MARKER.finditer(line)
        if not any(start < match.start() < end for start, end in quoted)
    ]


def read_markers(body: str) -> tuple[MarkedBody | None, list[Problem]]:
    """`body` with its markers taken out, and every problem found reading them.

    A marker is the last thing on its line. Anything but spaces and tabs after one is an
    error, and the result is then `None`, so that the body is not read with a marker as part
    of its text. Problems are numbered by line within `body`, from 1.

    `body` has to come from a file that `has_markers`: in any other, `^7be4` is text.
    """
    lines: list[str] = []
    markers: dict[int, str] = {}
    problems: list[Problem] = []
    for number, line in enumerate(split_lines(body, keepends=True), start=1):
        content = line.removesuffix("\n").removesuffix("\r") if line.endswith("\n") else line
        found = _find_markers(content)
        if not found:
            lines.append(line)
            continue
        marker = found[0]
        if content[marker.end() :].strip(_BLANK):
            message = (
                f"there is text after the marker {marker[0]}, which has to end its line; "
                "if it is not a marker, the text has to be in double quotes"
            )
            problems.append(Problem(number, ERROR, message))
            continue
        # The blank before a marker was written with it.
        lines.append(content[: max(marker.start() - 1, 0)] + line[len(content) :])
        markers[number] = marker[1]
    if problems:
        return None, problems
    return MarkedBody("".join(lines), markers), []


def _keys_by_start(keys: Collection[str]) -> dict[str, list[str]]:
    """The hashes among `keys` that start with each text a marker could be."""
    starts: dict[str, list[str]] = {}
    for key in dict.fromkeys(keys):
        if _HASH.fullmatch(key):
            for length in range(MIN_MARKER_LENGTH, HASH_LENGTH + 1):
                starts.setdefault(key[:length], []).append(key)
    return starts


def match_markers(items: Sequence[MarkedItem], keys: Collection[str]) -> Matches:
    """Which of the entries under `keys` belongs to each of `items`, one item to an entry.

    Markers are followed first. Where several items have the marker of one entry, because a
    line was copied with it, the entry belongs to the one whose hash is still the entry's
    key, or else to the first; the others have none. Then an item without a marker, or
    whose marker is not the start of exactly one key, gets the entry under its own hash, if
    no other item has it.
    """
    starts = _keys_by_start(keys)
    problems: list[Problem] = []
    marked: dict[str, list[int]] = {}
    by_hash: list[int] = []
    for index, item in enumerate(items):
        candidates = starts.get(item.marker, []) if item.marker is not None else []
        if len(candidates) == 1:
            marked.setdefault(candidates[0], []).append(index)
            continue
        by_hash.append(index)
        if item.marker is not None:
            message = f"the marker {MARKER_PREFIX}{item.marker} matches {'several entries' if candidates else 'no entry'}"
            problems.append(Problem(item.line, WARNING, message))

    matched: list[str | None] = [None] * len(items)
    for key, indexes in marked.items():
        unchanged = (index for index in indexes if items[index].key == key)
        matched[next(unchanged, indexes[0])] = key
    left = {key for key in keys if key not in marked}
    for index in by_hash:
        if items[index].key in left:
            matched[index] = items[index].key
            left.remove(items[index].key)
    return Matches(matched, [key for key in dict.fromkeys(keys) if key in left], problems)
