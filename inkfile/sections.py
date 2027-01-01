"""How a file's text divides into lines, and its lines into sections.

`docs/ink_format.md` holds the grammar this implements. Lines are classified first, each
one a fence line or a line of text, and only then grouped into sections.
"""

from __future__ import annotations

import string
from dataclasses import dataclass

#: What one of these files is called.
SUFFIX = ".ink"

#: The five characters a fence line opens with. Exactly five, not five or more.
FENCE = "====="

#: What follows the fence, before the section's name.
FENCE_PREFIX = "ink:"

#: The header: a YAML mapping of everything about the file that is not its main text.
SECTION_META = "meta"

#: The file's main text.
SECTION_BODY = "body"

#: The longest a section name may be.
MAX_NAME_LENGTH = 32

#: The characters a section name is made of.
NAME_CHARACTERS = frozenset(string.ascii_lowercase + "_")


@dataclass(frozen=True)
class Section:
    """One section as it was read: its name, its text, and the line its fence is on."""

    name: str
    text: str
    line: int


def split_lines(text: str, keepends: bool = False) -> list[str]:
    """`text`'s lines, each without its line ending unless `keepends` is true.

    A line ends at LF or CRLF and nowhere else. `str.splitlines` is not used because it
    also ends a line at a form feed, a lone CR, U+0085, U+2028 and several more, which
    here are ordinary characters inside a line.
    """
    lines = text.split("\n")
    last = lines.pop()
    if keepends:
        lines = [line + "\n" for line in lines]
    else:
        lines = [line.removesuffix("\r") for line in lines]
    return [*lines, last] if last else lines


def fence_line(name: str) -> str:
    """The line that opens the section called `name`."""
    return f"{FENCE} {FENCE_PREFIX}{name}\n"


def section_name(line: str) -> str | None:
    """The name the fence line `line` opens, or `None` where it is not a fence line.

    Exactly five `=`, then at least one space, then `ink:`, then the name, then only
    spaces before the end of the line. A tab anywhere, a sixth `=`, or a name with a
    character outside `NAME_CHARACTERS` all mean this is an ordinary line of text.
    """
    if not line.startswith(FENCE):
        return None
    rest = line[len(FENCE) :].removesuffix("\n").removesuffix("\r")
    if not rest.startswith(" "):
        return None
    rest = rest.lstrip(" ")
    if not rest.startswith(FENCE_PREFIX):
        return None
    name = rest[len(FENCE_PREFIX) :].rstrip(" ")
    if not name or len(name) > MAX_NAME_LENGTH or not set(name) <= NAME_CHARACTERS:
        return None
    return name


def read_sections(text: str) -> list[Section] | None:
    """`text`'s sections in the order they appear, or `None` where it has none.

    `None` covers the two cases that are all body and nothing else: a file with no fence
    line anywhere, and a file with text above its first fence. The second is malformed,
    and `check` reports it. It is read this way so that none of its text is lost.
    """
    found: list[tuple[str, int, list[str]]] = []
    for number, line in enumerate(split_lines(text, keepends=True), start=1):
        name = section_name(line)
        if name is not None:
            found.append((name, number, []))
        elif found:
            found[-1][2].append(line)
        else:
            return None
    if not found:
        return None
    return [Section(name, "".join(lines), number) for name, number, lines in found]
