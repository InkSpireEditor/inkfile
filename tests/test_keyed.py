"""Sections with one entry per hash."""

from __future__ import annotations

import json

import inkfile


def test_short_hash_is_the_start_of_blake2b() -> None:
    """The published `blake2b` digest of `abc` (RFC 7693, appendix A) starts this way."""
    assert inkfile.short_hash("abc") == "ba80a53f981c4d0d"


def test_entries_are_written_one_per_line_with_quoted_keys() -> None:
    """In the order given, each value as given."""
    text = inkfile.render_keyed({"b": '{color: "red"}', "1984891675846323": "[]"})
    assert text == '"b": {color: "red"}\n"1984891675846323": []\n'
    assert inkfile.read_keyed(text) == ({"b": {"color": "red"}, "1984891675846323": []}, [])


def test_scalars_are_read_as_text_even_without_quotes() -> None:
    """A number, an octal-looking number and a word YAML reads as a boolean."""
    entries, problems = inkfile.read_keyed("1984891675846323: [1, yes]\n0012345670123456: no\n")
    assert entries == {"1984891675846323": ["1", "yes"], "0012345670123456": "no"}
    assert not problems


def test_an_empty_section_has_no_entries() -> None:
    """Which is not the same as a section that cannot be read."""
    assert inkfile.read_keyed("") == ({}, [])
    assert inkfile.render_keyed({}) == ""


def test_a_section_that_cannot_be_read_says_why() -> None:
    """`None`, and one problem numbered within the section."""
    entries, problems = inkfile.read_keyed("a: b\nc: d: e\n")
    assert entries is None
    assert [(p.line, p.level) for p in problems] == [(2, inkfile.WARNING)]

    entries, problems = inkfile.read_keyed("- a\n")
    assert entries is None
    assert "not a mapping" in problems[0].message


def test_values_written_as_json_read_back_the_same() -> None:
    """Including an emoji, which `json.dumps` writes as two escapes, and half of one."""
    for value in ("Foo \U0001f600", "a\u2028b\x85c", 'quote " and \\', "\ud83d", "\ufeffFoo"):
        entries, _ = inkfile.read_keyed(inkfile.render_keyed({"a": json.dumps([value])}))
        assert entries == {"a": [value]}
