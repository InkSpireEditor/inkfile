"""A file's text as a header, a body and other sections, and back again."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .sections import SECTION_BODY, SECTION_META, fence_line, read_sections, section_name, split_lines

logger = logging.getLogger(__name__)

#: How much of a file `read_header` reads, so that reading only the headers of many files
#: does not load all of each of them.
MAX_HEADER_CHARACTERS = 64 * 1024


@dataclass(frozen=True)
class Document:
    """One parsed `.ink` file."""

    #: The `ink:meta` mapping. Empty when there is none, or when it could not be read.
    metadata: dict = field(default_factory=dict)
    #: The `ink:body` section, or the whole file where there are no sections.
    body: str = ""
    #: Every other section, by name, as text, in the order they were read.
    sections: dict[str, str] = field(default_factory=dict)
    #: The text `metadata` was read from, or `None` where there is no `ink:meta` section.
    #: Given to `render`, it keeps the comments and layout of a header that has not
    #: changed. Two documents that differ only here are equal: they say the same thing.
    header: str | None = field(default=None, compare=False)


class _Dumper(yaml.SafeDumper):
    """Writes a value of several lines as a block, so it stays readable."""


def _represent_str(dumper: yaml.SafeDumper, data: str) -> yaml.ScalarNode:
    """`data` as a YAML scalar, in block style where it has more than one line."""
    style = "|" if "\n" in data else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", data, style=style)


_Dumper.add_representer(str, _represent_str)


def dump_yaml(document: dict) -> str:
    """`document` as YAML, keys in the order they were inserted.

    Anything YAML does not carry into a parsed document (comments, blank lines, quoting
    style) is not preserved by a read and a write through here.
    """
    return yaml.dump(
        document,
        Dumper=_Dumper,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
    )


def _mapping(header: str) -> dict:
    """`header` as a mapping, or empty where it is not one or is not YAML."""
    try:
        loaded = yaml.safe_load(header)
    except (yaml.YAMLError, ValueError) as error:
        # A `ValueError` is a date that does not exist, such as `2026-13-45`.
        logger.warning("the meta section could not be parsed: %s", error)
        return {}
    if loaded is None:
        return {}
    if not isinstance(loaded, dict):
        logger.warning("the meta section is not a mapping: %r", loaded)
        return {}
    return loaded


def parse(text: str) -> Document:
    """`text` as a header, a body and whatever other sections it carries.

    A file with no sections is all body, with no metadata and no sections. A section named
    twice keeps its last occurrence, as a YAML mapping would. Nothing is raised for a
    malformed file; `check` is where its problems are reported.
    """
    sections = read_sections(text)
    if sections is None:
        return Document(body=text)

    held: dict[str, str] = {}
    for section in sections:
        if section.name in held:
            logger.warning(
                'the section "%s" appears more than once; the last one wins', section.name
            )
        held[section.name] = section.text

    header = held.pop(SECTION_META, None)
    body = held.pop(SECTION_BODY, "")
    return Document(metadata=_mapping(header or ""), body=body, sections=held, header=header)


def _still_says(header: str, metadata: dict) -> bool:
    """Whether the text `header` still holds exactly `metadata`, key order included.

    Compared as YAML rather than with `==`, which calls `1`, `1.0` and `True` equal.
    """
    return dump_yaml(_mapping(header)) == dump_yaml(metadata)


def render(
    metadata: dict, body: str, sections: Mapping[str, str], *, header: str | None = None
) -> str:
    """A file's text: `metadata`, then `body`, then `sections` in the order given.

    Those three are required, because a section derived from the body must be written with
    it: a signature that defaulted either away would make writing a body without the
    section that describes it an easy mistake.

    `header` is the text `metadata` was read from (`Document.header`). Where it still says
    the same as `metadata` it is written as it is, comments and layout included; where
    `metadata` has changed it is ignored, and `metadata` is written as YAML. A header that
    could not be read as a mapping counts as an empty one, so it is kept for as long as
    `metadata` is empty.

    With no header and no other sections, no fences are written at all, so a file that
    needs none is plain text. Keys are written in the order the mapping holds them.

    A fence has to start a line, so a section with another after it is given a closing
    newline where it has none.

    Raises `ValueError` on a body holding a line that would read back as a fence, rather
    than writing a file it could not parse. Escaping it silently would change the body.
    """
    for number, line in enumerate(split_lines(body, keepends=True), start=1):
        if section_name(line) is not None:
            raise ValueError(
                f"line {number} of the body reads as a section fence: {line.strip()!r}"
            )

    if header is None or not _still_says(header, metadata):
        header = dump_yaml(metadata) if metadata else None
    if header is None and not sections:
        return body

    written = [(SECTION_BODY, body), *sections.items()]
    if header is not None:
        written.insert(0, (SECTION_META, header))

    parts: list[str] = []
    for name, text in written:
        if parts and parts[-1] and not parts[-1].endswith("\n"):
            parts.append("\n")
        parts.append(fence_line(name))
        parts.append(text)
    return "".join(parts)


def render_with(document: Document, body: str, name: str, text: str | None) -> str:
    """`document`'s text with `body` as its body and the section `name` set to `text`.

    `text` of `None` removes that section. The header and every other section are
    `document`'s own.
    """
    sections = dict(document.sections)
    if text is None:
        sections.pop(name, None)
    else:
        sections[name] = text
    return render(document.metadata, body, sections, header=document.header)


def read_header(path: Path) -> dict:
    """The `ink:meta` mapping of the file at `path`, without reading all of it.

    A file that cannot be read, or that does not open with a `meta` section, has no
    metadata. So does one whose `meta` section is longer than `MAX_HEADER_CHARACTERS`,
    which is told from a short file by whether the read stopped at that limit or at the
    end of the file: a `meta` section with nothing after it is the whole file only in the
    second case.
    """
    try:
        # `newline=""` turns off Python's own newline translation, which would make a
        # lone CR end a line.
        with path.open("r", encoding="utf-8", newline="") as handle:
            start = handle.read(MAX_HEADER_CHARACTERS)
    except (OSError, UnicodeDecodeError) as error:
        logger.warning("%s could not be read: %s", path, error)
        return {}

    sections = read_sections(start)
    if not sections or sections[0].name != SECTION_META:
        return {}
    if len(sections) < 2 and len(start) == MAX_HEADER_CHARACTERS:
        return {}
    return _mapping(sections[0].text)
