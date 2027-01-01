"""How something wrong with a file is described."""

from __future__ import annotations

from dataclasses import dataclass

ERROR = "error"
WARNING = "warning"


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
