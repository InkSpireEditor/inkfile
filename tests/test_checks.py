"""What `check` reports."""

from __future__ import annotations

import inkfile as ink

META = ink.fence_line(ink.SECTION_META)
BODY = ink.fence_line(ink.SECTION_BODY)
NOTES = ink.fence_line("notes")


def test_text_alone_has_nothing_to_report() -> None:
    """A file with no sections is all body, and the body is not examined."""
    assert ink.check("- Project\n") == []
    assert ink.check("") == []
    assert ink.check("- Project\n\n---\n\n- Goals\n") == []


def test_a_good_file_has_nothing_to_report() -> None:
    """A header, a body and a `notes` section: nothing wrong."""
    text = f"{META}kind: example\ntitle: Project\n{BODY}- Project\n{NOTES}h: x\n"
    assert ink.check(text, sections=("notes",)) == []


def test_an_unknown_header_key_is_not_reported_here() -> None:
    """Unless the caller asks for it."""
    assert ink.check(f"{META}owner: Jane Doe\nstatus: 3\n{BODY}- Project\n") == []


def test_an_empty_meta_section_has_nothing_to_report() -> None:
    """An empty header is fine."""
    assert ink.check(f"{META}{BODY}- Project\n") == []


def test_text_above_the_first_section_is_an_error_on_the_first_line() -> None:
    """A file that would have read as all body because of it is reported."""
    problems = ink.check(f"- Project\n{BODY}- Goals\n")
    assert [(p.line, p.level) for p in problems] == [(1, ink.ERROR)]
    assert "above its first section" in problems[0].message


def test_a_header_that_is_not_yaml_is_an_error_where_yaml_says() -> None:
    """Unparseable YAML in the header is an error."""
    problems = ink.check(f"{META}title: [unclosed\n{BODY}- Project\n")
    assert [p.level for p in problems] == [ink.ERROR]
    assert "not valid YAML" in problems[0].message


def test_a_header_that_is_not_a_mapping_is_an_error() -> None:
    """A header that is a list is an error on its first line."""
    problems = ink.check(f"{META}- one\n{BODY}- Project\n")
    assert [(p.line, p.level) for p in problems] == [(2, ink.ERROR)]
    assert "mapping" in problems[0].message


def test_an_unknown_section_is_a_warning_on_its_fence() -> None:
    """A section the caller did not name is a warning on its fence line."""
    problems = ink.check(f"{BODY}- Project\n===== ink:outline\nx\n")
    assert [(p.line, p.level) for p in problems] == [(3, ink.WARNING)]
    assert '"outline"' in problems[0].message


def test_a_section_opened_twice_is_an_error_on_the_second_fence() -> None:
    """The second fence of a repeated section is the one reported."""
    problems = ink.check(f"{BODY}- First\n{BODY}- Second\n")
    assert [(p.line, p.level) for p in problems] == [(3, ink.ERROR)]
    assert "more than once" in problems[0].message


def test_a_header_below_the_first_section_is_an_error() -> None:
    """A `meta` section anywhere but first is an error on its fence."""
    problems = ink.check(f"{BODY}- Project\n{META}kind: example\n")
    assert [(p.line, p.level) for p in problems] == [(3, ink.ERROR)]
    assert "come first" in problems[0].message


def test_every_problem_is_reported_in_line_order() -> None:
    """Problems come out sorted by line."""
    problems = ink.check(f"{BODY}- First\n===== ink:outline\nx\n{BODY}- Second\n")
    assert [(p.line, p.level) for p in problems] == [(3, ink.WARNING), (5, ink.ERROR)]


# --- what the caller knows -------------------------------------------------


def _text(value: object) -> list[tuple[str, str]]:
    """A key check that accepts only text."""
    return [] if isinstance(value, str) else [(ink.ERROR, "has to be text")]


def test_a_known_key_is_checked_and_reported_on_its_own_line() -> None:
    """The check sees only the value; the line is added to what it answers."""
    text = f"{META}title: Foo\nstatus: 3\n{BODY}Foo\n"
    assert ink.check(text, keys={"title": _text, "status": _text}) == [
        ink.Problem(3, ink.ERROR, "has to be text")
    ]


def test_an_unknown_key_is_a_warning_when_asked_for() -> None:
    """On the line of that key."""
    problems = ink.check(
        f"{META}title: Foo\nowner: Jane Doe\n{BODY}Foo\n", keys={"title": _text}, warn_unknown_keys=True
    )
    assert [(p.line, p.level) for p in problems] == [(3, ink.WARNING)]
    assert '"owner"' in problems[0].message


def test_a_key_is_found_however_it_is_written() -> None:
    """Quoted, after a value of several lines, and after a character YAML alone counts as
    a line ending."""
    text = f'{META}note: "a\u2028b"\nsummary: |\n  title: no\n"title" : 3\n12: x\n{BODY}Foo\n'
    problems = ink.check(text, keys={"note": _text, "title": _text, "summary": _text}, warn_unknown_keys=True)
    assert [(p.line, p.level) for p in problems] == [(5, ink.ERROR), (6, ink.WARNING)]


def test_merged_keys_are_checked() -> None:
    """A key that comes from a YAML merge has no line of its own, so the fence's is used."""
    text = f"{META}a: &a {{title: 3}}\n<<: *a\n{BODY}Foo\n"
    assert ink.check(text, keys={"title": _text}) == [ink.Problem(1, ink.ERROR, "has to be text")]


def test_a_date_that_does_not_exist_is_an_error() -> None:
    """PyYAML raises a plain `ValueError` for one, with no position."""
    problems = ink.check(f"{META}day: 2026-13-45\n{BODY}Foo\n")
    assert [(p.line, p.level) for p in problems] == [(1, ink.ERROR)]
