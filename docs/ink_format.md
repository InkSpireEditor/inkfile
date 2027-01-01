# The `.ink` format

A file is a sequence of sections. Each opens with a fence line naming it, and runs to the
next fence line or to the end of the file:

```
===== ink:meta
title: Example Title
===== ink:body
The main text.
===== ink:notes
"7be48fc73f0ebe9c": {color: "blue"}
```

A file with no fence line anywhere is all body, so a plain text file is a valid `.ink` file.

## Grammar

Lines are classified first, then grouped. The notation is ABNF (RFC 5234), where `%s` makes a
string case-sensitive (RFC 7405):

```abnf
; lexical: classify each line
fence-line = "=====" 1*SP %s"ink:" name *SP EOL
name       = 1*32( %x61-7A / "_" )        ; lowercase ASCII and underscore
text-line  = *( %x00-09 / %x0B-FF ) EOL   ; any line that is not a fence-line
EOL        = LF / CRLF                    ; optional on the last line of the file

; syntactic: over the classified lines
file     = bare / *section
bare     = *text-line                     ; no fence anywhere: the whole file is body
section  = fence-line *text-line
```

- **Lines** end at LF or CRLF only. A lone CR, a form feed, U+0085 and U+2028 are ordinary
  characters inside a line.
- **A fence** has exactly five `=` and starts its line. At least one space comes before
  `ink:`, and spaces may follow the name. A tab is not a space.
- **No section is required.**
- **Text above the first fence** makes the whole file body, fences included, so that no text
  is lost. `check` reports it.
- **A section opened twice** keeps its last occurrence. `check` reports it.
- **An unknown section** is kept as text and written back. `check` warns about it.
- **A fence-like line inside the body** cannot be represented. `render` raises `ValueError`.

## Sections

**`ink:meta`**, the header, is a YAML mapping and comes first: `read_header` reads only the
first 65 536 characters of a file, so that listing many files does not load all of each. A
header that is not YAML, or not a mapping, costs the metadata and nothing else.

**`ink:body`** is the main text. This library does not interpret it.

Any other section belongs to the program that writes it. Two rules help to choose where
something goes:

- The header holds what does not depend on the body. What is derived from the body goes in a
  section of its own.
- A section derived from the body is written together with it, which is why `render` requires
  the header, the body and the other sections in one call.

## Sections keyed by a hash

`read_keyed` and `render_keyed` handle a section with one entry per line, each under a hash:

```
"47f57caaa4fb330e": [[18, 45, "bold"]]
"1984891675846323": {color: "red"}
```

The key is always written quoted. A hash made only of digits would otherwise be a number in
YAML. Reading takes every scalar as text, so a key whose quotes were removed by hand is still
read correctly.

`short_hash` is the first 16 hexadecimal characters of the `blake2b` digest of a text's UTF-8
bytes. Which text is hashed is the program's choice.

## Markers

An entry kept under a hash is lost when the text that was hashed is edited by hand. A marker
on the line prevents that. It is the start of the entry's hash:

```
===== ink:meta
markers: true
===== ink:body
- Project
  - Goals ^7be4
===== ink:notes
"7be48fc73f0ebe9c": {color: "blue"}
```

Markers exist only in a file whose header says `markers: true`. In any other, `^7be4` is text.

```abnf
; lexical: a line of the body that has a marker
marked-line = [ text-start WSP ] marker *WSP EOL
text-start  = *( %x00-09 / %x0B-FF )      ; the line without its marker
marker      = "^" 4*16( DIGIT / %x61-66 ) ; lowercase hexadecimal
```

- **A marker ends its line.** Only spaces and tabs may follow it. With any other text after
  it, as in `- Goals ^7be4 and more`, the body cannot be read: `read_markers` returns nothing
  and says which line is wrong, and `check` reports an error.
- **Text that looks like a marker** is written in double quotes, with JSON's escapes:
  `- "Foo ^7be4"`. A marker is not looked for inside a double-quoted string. Quotes around any
  other text are part of it. `2^1024` has no space before its `^`, so it is only text.
- **Length.** A marker has 4 characters, or as many as it takes for no other key of the
  section to start with them. Only a hash of 16 characters gets one.
- **Written with the hash.** When the hash changes, so does the marker. A file is always
  written with markers and entries that match.

Entries are given to the items of the body in this order:

1. An item with a marker gets the entry whose key starts with it, whatever its text is now. If
   a line was copied with its marker, the copy whose hash is still the key gets the entry, or
   else the first one. The others get none.
2. An item with no marker gets the entry under its own hash, if it is still free. So does one
   whose marker matches no entry, or several, which is also a warning.
3. What to do with an entry left over is the program's choice.

## Reading and writing back

Writing back what was read gives the same bytes, except that:

- a section with another after it is given a closing newline where it has none;
- fence lines are written in their standard form: one space before `ink:`, none after the
  name, and LF;
- a file with only a body loses its `ink:body` fence, and one with other sections but no
  `ink:body` gains one;
- sections are written in the order `meta`, `body`, then the others in the order read, and
  only the last occurrence of a repeated section is written;
- a header whose values have changed, or that is rendered without `header=`, is written as
  new YAML, without its comments and layout.
