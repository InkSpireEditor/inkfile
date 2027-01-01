"""What is wrong with a file, which reading it (`document.parse`) never says."""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable, Mapping
from typing import Any

import yaml
from yaml.constructor import SafeConstructor

from .markers import MARKERS_KEY, has_markers, read_markers
from .problems import ERROR, WARNING, Problem, yaml_problem
from .sections import SECTION_BODY, SECTION_META, Section, read_sections, section_name, split_lines

#: Checks the value of one header key. Takes the value as YAML reads it, and answers a
#: `(level, message)` pair for each problem, `level` being `ERROR` or `WARNING`.
type KeyCheck = Callable[[Any], Iterable[tuple[str, str]]]


def _key_lines(text: str) -> dict[object, int]:
    """The line each key of the YAML mapping `text` is written on, counted from 1."""
    root = yaml.compose(text, Loader=yaml.SafeLoader)
    assert isinstance(root, yaml.MappingNode)  # the caller has loaded it as a mapping
    constructor = SafeConstructor()
    return {
        constructor.construct_object(key, deep=True): text.count("\n", 0, key.start_mark.index) + 1
        for key, _value in root.value
        if key.tag != "tag:yaml.org,2002:merge"  # `<<`, which is not a key of its own
    }


def _check_markers(value: object) -> list[tuple[str, str]]:
    """An error for a `markers` key that says neither that there are markers nor that there
    are none."""
    if isinstance(value, bool):
        return []
    return [(ERROR, f'"{MARKERS_KEY}" has to be true or false')]


def _marker_problems(found: list[Section]) -> list[Problem]:
    """Everything wrong with the markers in the body, in a file whose header turns them on.

    Of a section opened twice, the last is the one read, as in `document.parse`.
    """
    last = {section.name: section for section in found}
    meta, body = last.get(SECTION_META), last.get(SECTION_BODY)
    if meta is None or body is None:
        return []
    try:
        metadata = yaml.safe_load(meta.text)
    except (yaml.YAMLError, ValueError):  # reported with the header's own problems
        return []
    if not isinstance(metadata, dict) or not has_markers(metadata):
        return []
    _, problems = read_markers(body.text)
    return [Problem(body.line + p.line, p.level, p.message) for p in problems]


def _header_problems(
    section: Section, keys: Mapping[str, KeyCheck], warn_unknown_keys: bool
) -> list[Problem]:
    """Everything wrong inside a `meta` section."""
    try:
        loaded = yaml.safe_load(section.text)
    except (yaml.YAMLError, ValueError) as error:
        line, detail = yaml_problem(section.text, error)
        return [
            Problem(section.line + line, ERROR, f"the meta section is not valid YAML: {detail}")
        ]

    if loaded is None:
        return []
    if not isinstance(loaded, dict):
        return [
            Problem(
                section.line + 1,
                ERROR,
                "the meta section has to be a mapping of keys to values (this is "
                f"{type(loaded).__name__})",
            )
        ]

    problems: list[Problem] = []
    lines = _key_lines(section.text)
    for key, value in loaded.items():
        line = section.line + lines.get(key, 0)
        if key in keys:
            problems += [Problem(line, level, message) for level, message in keys[key](value)]
        elif warn_unknown_keys:
            problems.append(Problem(line, WARNING, f'the key "{key}" means nothing here'))
    return problems


def check(
    text: str,
    *,
    sections: Collection[str] = (),
    keys: Mapping[str, KeyCheck] | None = None,
    warn_unknown_keys: bool = False,
) -> list[Problem]:
    """Everything wrong with `text`'s sections and header, in line order.

    `sections` names the sections the caller gives a meaning to, beside `meta` and `body`;
    any other is a warning. `keys` maps each header key the caller knows to the function
    that checks its value, whose problems are reported on the line of that key. A key not
    in `keys` is a warning only if `warn_unknown_keys` is true.

    The key `markers` has a meaning of its own (see `markers`) and is always known. Where it
    is `true`, a marker in the body with text after it is an error. Nothing else in the body
    is examined, so a file with no sections, which is all body, has nothing to report.
    """
    found = read_sections(text)
    if found is None:
        if any(section_name(line) is not None for line in split_lines(text, keepends=True)):
            return [Problem(1, ERROR, "the file has text above its first section")]
        return []

    known = {SECTION_META, SECTION_BODY, *sections}
    known_keys = {MARKERS_KEY: _check_markers, **(keys or {})}
    problems = _marker_problems(found)
    seen: set[str] = set()
    for index, section in enumerate(found):
        if section.name in seen:
            problems.append(
                Problem(
                    section.line, ERROR, f'the section "{section.name}" is opened more than once'
                )
            )
        seen.add(section.name)

        if section.name == SECTION_META:
            if index != 0:
                problems.append(
                    Problem(
                        section.line,
                        ERROR,
                        "the meta section has to come first, or reading only the header "
                        "will not find it",
                    )
                )
            problems += _header_problems(section, known_keys, warn_unknown_keys)
        elif section.name not in known:
            problems.append(
                Problem(
                    section.line, WARNING, f'the section "{section.name}" means nothing here'
                )
            )

    problems.sort(key=lambda problem: (problem.line, problem.level))
    return problems
