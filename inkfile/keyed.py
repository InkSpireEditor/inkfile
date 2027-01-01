"""Sections that record something about parts of the body, each under a hash.

    "47f57caaa4fb330e": [[18, 45, "bold"]]
    "1984891675846323": {color: "red"}

One line per entry: a quoted key, then a value in YAML's one-line style. What is hashed,
and what a value means, is up to the program using the section.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping

import yaml

from .problems import WARNING, Problem, yaml_problem

#: How many hexadecimal characters of the digest a key keeps: 64 bits of it.
HASH_LENGTH = 16


class _TextLoader(yaml.BaseLoader):
    """Reads every scalar as the text it is written as, and JSON's escapes as JSON does.

    JSON may write a character above U+FFFF, such as an emoji, as two escapes (a surrogate
    pair, `\\ud83d\\ude00`). YAML reads those as two characters, neither of them valid on
    its own, where JSON reads one.
    """

    def construct_scalar(self, node: yaml.ScalarNode) -> str:
        """`node`'s text, with each surrogate pair joined into the character it stands for."""
        text = super().construct_scalar(node)
        return text.encode("utf-16", "surrogatepass").decode("utf-16", "surrogatepass")


def short_hash(text: str) -> str:
    """The first `HASH_LENGTH` hexadecimal characters of the `blake2b` digest of `text`'s
    UTF-8 bytes."""
    return hashlib.blake2b(text.encode("utf-8")).hexdigest()[:HASH_LENGTH]


def read_keyed(text: str) -> tuple[dict[str, object] | None, list[Problem]]:
    """The entries of a section's `text`, by key, and every problem found reading it.

    The entries are `None` where `text` is not YAML or not a mapping, and empty where it
    holds nothing, so that the two can be told apart. Problems are numbered by line within
    `text`, from 1.

    Every scalar is read as the text it is written as. A hash made only of digits would
    otherwise be read as a number where its quotes are missing, and then match nothing.
    """
    try:
        loaded = yaml.load(text, Loader=_TextLoader)
    except yaml.YAMLError as error:
        line, detail = yaml_problem(text, error)
        return None, [Problem(max(line, 1), WARNING, f"the section is not valid YAML: {detail}")]
    if loaded is None:
        return {}, []
    if not isinstance(loaded, dict):
        return None, [Problem(1, WARNING, "the section is not a mapping of keys to values")]
    return loaded, []


def render_keyed(entries: Mapping[str, str]) -> str:
    """`entries` as a section's text: one line each, in the order given, the key quoted.

    Each value is written as it is given, so it must already be YAML on a single line,
    which JSON without line breaks is.
    """
    return "".join(f"{json.dumps(key)}: {value}\n" for key, value in entries.items())
