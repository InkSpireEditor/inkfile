"""Markers on the lines of a body, and the entries they lead to."""

from __future__ import annotations

import random
from pathlib import Path

import pytest

import inkfile
from inkfile import ERROR, WARNING, MarkedItem

GOALS = "7be48fc73f0ebe9c"
RISKS = "32a21dfedf2cf99c"
#: A header that turns markers on, and the fence of the body, which is then on line 3.
HEADER = "===== ink:meta\nmarkers: true\n===== ink:body\n"


def _read(body: str) -> tuple[str, dict[int, str]]:
    """`body`'s text and markers, for a body that has nothing wrong."""
    marked, problems = inkfile.read_markers(body)
    assert marked is not None and not problems
    return marked.text, marked.markers


@pytest.mark.parametrize(
    "metadata, expected",
    [({"markers": True}, True), ({"markers": False}, False), ({"markers": "true"}, False), ({}, False)],
)
def test_only_true_turns_markers_on(metadata: dict, expected: bool) -> None:
    """Not the text "true", which a program could have written by mistake."""
    assert inkfile.has_markers(metadata) is expected


def test_a_marker_is_the_start_of_its_key() -> None:
    """Four characters where that is enough."""
    assert inkfile.make_markers([GOALS, RISKS]) == {GOALS: "7be4", RISKS: "32a2"}
    assert not inkfile.make_markers([])


def test_a_marker_is_longer_where_keys_start_alike() -> None:
    """Long enough for each of them to lead to one key, and no longer."""
    keys = ["7be48fc73f0ebe9c", "7be48fd000000000", "7be4900000000000", "0000000000000000"]
    assert inkfile.make_markers(keys) == dict(zip(keys, ["7be48fc", "7be48fd", "7be49", "0000"]))
    assert inkfile.make_markers(["0" * 16, "0" * 15 + "1"]) == {"0" * 16: "0" * 16, "0" * 15 + "1": "0" * 15 + "1"}


def test_a_key_that_is_not_a_hash_has_no_marker() -> None:
    """But no marker is made that would also be the start of it."""
    other = "7be48fc7-0000-4000-8000-000000000000"
    assert inkfile.make_markers([GOALS, other]) == {GOALS: "7be48fc73"}


@pytest.mark.parametrize("ending", ["\n", "\r\n", ""])
@pytest.mark.parametrize("line", ["- Goals", "- ", "", " ", "- Foo  "])
def test_a_marker_is_taken_out_as_it_was_added(line: str, ending: str) -> None:
    """With the line's own spaces and line ending left as they were."""
    assert _read(inkfile.add_marker(line, "7be4") + ending) == (line + ending, {1: "7be4"})


def test_markers_are_numbered_by_line() -> None:
    """Blank lines count, and a line without a marker is left as it is."""
    body = "- Project\n\n  - Goals ^7be4\n  - Foo \n  - Risks\t^32a21dfedf2cf99c \t\n"
    expected = "- Project\n\n  - Goals\n  - Foo \n  - Risks\n"
    assert _read(body) == (expected, {3: "7be4", 5: "32a21dfedf2cf99c"})


@pytest.mark.parametrize(
    "text",
    ["2^1024", "^7be", "^7BE4", "^7be48fc73f0ebe9c0", "^ 7be4", "^7be4.", "Foo^7be4", "^xyz4", "a\u00a0^7be4", "a\r^7be4"],
)
def test_what_only_resembles_a_marker_is_text(text: str) -> None:
    """Too short, too long, not hexadecimal, or not a word between spaces or tabs."""
    assert _read(f"- {text}\n") == (f"- {text}\n", {})
    assert inkfile.quote_text(text) == text


@pytest.mark.parametrize("rest", [" and more", "\tx", " ^32a2", ' "Foo"', " \r"])
def test_text_after_a_marker_is_an_error(rest: str) -> None:
    """And nothing is read, so that the marker does not become part of the text."""
    marked, problems = inkfile.read_markers(f"- Project\n- Goals ^7be4{rest}\n- Foo ^32a2 x\n")
    assert marked is None
    # A carriage return is a part of the line ending only right before its line feed.
    expected = [3] if rest == " \r" else [2, 3]
    assert [(p.line, p.level) for p in problems] == [(line, ERROR) for line in expected]
    assert "text after the marker" in problems[0].message


def test_a_marker_in_double_quotes_is_text() -> None:
    """Wherever the quotes are on the line; the one outside them is the marker."""
    body = '- "Foo ^7be4"\n- "Foo ^7be4 \\" ^32a2 x" ^7be4\n- 5" ^32a2\n'
    expected = '- "Foo ^7be4"\n- "Foo ^7be4 \\" ^32a2 x"\n- 5"\n'
    assert _read(body) == (expected, {2: "7be4", 3: "32a2"})


@pytest.mark.parametrize(
    "text, written",
    [
        ("Foo ^7be4", '"Foo ^7be4"'),
        ("^7be4", '"^7be4"'),
        ('say "^7be4 x" ^7be4', '"say \\"^7be4 x\\" ^7be4"'),
        ("é ^7be4", '"é ^7be4"'),
        ('"Foo"', '"Foo"'),
        ('"Foo', '"Foo'),
        ("Foo", "Foo"),
        ("", ""),
        # In quotes already, and would lose them.
        ('"^7be4 x"', '"\\"^7be4 x\\""'),
    ],
)
def test_text_is_quoted_only_where_it_has_to_be(text: str, written: str) -> None:
    """And reads back the same either way."""
    assert inkfile.quote_text(text) == written
    assert inkfile.unquote_text(written) == text


def test_a_quoted_string_that_cannot_be_read_is_kept() -> None:
    """`\\q` is not an escape."""
    assert inkfile.unquote_text('"Foo \\q ^7be4"') == '"Foo \\q ^7be4"'


def test_any_text_reads_back_the_same_beside_any_marker() -> None:
    """Random texts made of the pieces that could be mistaken for one another."""
    source = random.Random(1)
    pieces = ["Foo", "^7be4", "^32a21dfedf2cf99c", '"', "\\", " ", " ", "\t", "\\u005e7be4", "^", "é", "\u2028", "\r", "😀"]
    for _ in range(20_000):
        text = "".join(source.choices(pieces, k=source.randint(0, 7)))
        marker = source.choice([None, "abcd"])
        line = "- " + inkfile.quote_text(text)
        if marker is not None:
            line = inkfile.add_marker(line, marker)
        # Something after the text, so that its last character is not taken for a line ending.
        read, markers = _read(line + "\n" if not line.endswith("\r") else line)
        content = read.removesuffix("\n").removeprefix("- ")
        assert (inkfile.unquote_text(content), markers.get(1)) == (text, marker)


def test_an_entry_follows_its_marker_when_the_text_changes() -> None:
    """Even where a new item now has the hash the entry is under."""
    items = [MarkedItem(GOALS, 2), MarkedItem("a" * 16, 3, "7be4"), MarkedItem(RISKS, 4, "32a2")]
    matches = inkfile.match_markers(items, [GOALS, RISKS])
    assert matches.keys == [None, GOALS, RISKS]
    assert not matches.unmatched and not matches.problems


def test_of_a_line_copied_with_its_marker_one_keeps_the_entry() -> None:
    """The one that has not changed, or else the first."""
    changed, other, same = MarkedItem("a" * 16, 1, "7be4"), MarkedItem("b" * 16, 2, "7be4"), MarkedItem(GOALS, 3, "7be4")
    assert inkfile.match_markers([changed, other, same], [GOALS]).keys == [None, None, GOALS]
    assert inkfile.match_markers([changed, other], [GOALS]).keys == [GOALS, None]


def test_without_a_marker_the_hash_finds_the_entry() -> None:
    """Once: a second item with the same hash has none."""
    items = [MarkedItem(GOALS, 1), MarkedItem(GOALS, 2), MarkedItem("a" * 16, 3)]
    matches = inkfile.match_markers(items, [RISKS, GOALS])
    assert (matches.keys, matches.unmatched, matches.problems) == ([GOALS, None, None], [RISKS], [])


def test_a_marker_that_leads_nowhere_is_a_warning_and_the_hash_is_used() -> None:
    """Whether no entry or several start with it."""
    alike = "7be4" + "0" * 12
    items = [MarkedItem(GOALS, 5, "7be4"), MarkedItem(RISKS, 6, "ffff")]
    matches = inkfile.match_markers(items, [GOALS, alike, RISKS])
    assert (matches.keys, matches.unmatched) == ([GOALS, RISKS], [alike])
    assert [(p.line, p.level) for p in matches.problems] == [(5, WARNING), (6, WARNING)]
    assert "several entries" in matches.problems[0].message
    assert "no entry" in matches.problems[1].message


def test_a_key_that_is_not_a_hash_is_matched_only_whole() -> None:
    """A marker never leads to it."""
    key = "7be48fc7-0000-4000-8000-000000000000"
    matches = inkfile.match_markers([MarkedItem("a" * 16, 1, "7be48fc7")], [key])
    assert (matches.keys, matches.unmatched) == ([None], [key])


def test_check_reports_text_after_a_marker_by_line_in_the_file() -> None:
    """Only in the body, and only where the header turns markers on."""
    body = "- Project\n  - Goals ^7be4 x\n"
    problems = inkfile.check(f"{HEADER}{body}===== ink:notes\nFoo ^7be4 x\n", sections=("notes",))
    assert [(p.line, p.level) for p in problems] == [(5, ERROR)]
    for text in (body, f"===== ink:body\n{body}", f"{HEADER.replace('true', 'false')}{body}"):
        assert not inkfile.check(text)


def test_check_knows_the_markers_key() -> None:
    """It is no unknown key, and its value is true or false."""
    assert not inkfile.check(HEADER, warn_unknown_keys=True)
    problems = inkfile.check(HEADER.replace("true", "3"))
    assert [(p.line, p.level) for p in problems] == [(2, ERROR)]
    assert "true or false" in problems[0].message


@pytest.mark.parametrize("header", ["[unclosed", "- one", "markers: 2026-13-45"])
def test_check_reports_a_header_it_cannot_read_once(header: str) -> None:
    """The markers of such a file are not examined."""
    problems = inkfile.check(f"===== ink:meta\n{header}\n===== ink:body\nFoo ^7be4 x\n")
    assert [p.level for p in problems] == [ERROR]


def test_a_marked_file_is_read_and_written_back() -> None:
    """The example file: same bytes, and each entry on its line."""
    text = (Path(__file__).parent / "data" / "markers.ink").read_text(encoding="utf-8")
    document = inkfile.parse(text)
    assert inkfile.has_markers(document.metadata) and not inkfile.check(text, sections=("notes",))
    assert inkfile.render(document.metadata, document.body, document.sections, header=document.header) == text

    plain, markers = _read(document.body)
    lines = inkfile.split_lines(plain)
    assert [inkfile.unquote_text(line.strip()[2:]) for line in lines] == ["Project", "Goals", "Foo ^7be4", '"Bar"', "Risks"]
    entries, _ = inkfile.read_keyed(document.sections["notes"])
    assert entries is not None
    items = [MarkedItem("a" * 16, number, markers.get(number)) for number in range(1, 6)]
    assert inkfile.match_markers(items, entries).keys == [None, GOALS, None, None, RISKS]
