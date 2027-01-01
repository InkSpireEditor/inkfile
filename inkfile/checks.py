"""What is wrong with a file, which reading it (`document.parse`) never says."""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import dataclass
from typing import Any

import yaml
from yaml.constructor import SafeConstructor

from .sections import SECTION_BODY, SECTION_META, Section, read_sections, section_name, split_lines

ERROR = "error"
WARNING = "warning"

#: Checks the value of one header key. Takes the value as YAML reads it, and answers a
#: `(level, message)` pair for each problem, `level` being `ERROR` or `WARNING`.
type KeyCheck = Callable[[Any], Iterable[tuple[str, str]]]


@dataclass(frozen=True)
class Problem:
    """Something wrong, at the line it is on."""

    line: int
    level: str
    message: str


def yaml_problem(text: str, error: Exception) -> tuple[int, str]:
    """Where in `text` the YAML reader stopped, as a line counted from 1, and why.

    The line is `0` for an `error` that does not say where it is. Lines are counted from
    the character the reader stopped at, because its own line numbers also count U+0085,
    U+2028 and U+2029 as line endings.
    """
    mark = getattr(error, "problem_mark", None)
    line = text.count("\n", 0, mark.index) + 1 if mark is not None else 0
    return line, getattr(error, "problem", None) or str(error)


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

    A file with no sections has nothing to report: it is all body, and the body is not
    examined.
    """
    found = read_sections(text)
    if found is None:
        if any(section_name(line) is not None for line in split_lines(text, keepends=True)):
            return [Problem(1, ERROR, "the file has text above its first section")]
        return []

    known = {SECTION_META, SECTION_BODY, *sections}
    problems: list[Problem] = []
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
            problems += _header_problems(section, keys or {}, warn_unknown_keys)
        elif section.name not in known:
            problems.append(
                Problem(
                    section.line, WARNING, f'the section "{section.name}" means nothing here'
                )
            )

    problems.sort(key=lambda problem: (problem.line, problem.level))
    return problems
