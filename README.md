# inkfile

A Python library that reads, writes and checks `.ink` files: plain text in named sections.

```
===== ink:meta
title: Example Title
===== ink:body
The main text.
```

The format gives a meaning to two sections only: `ink:meta`, a YAML header, and `ink:body`,
the main text. A program that uses it can add sections and header keys of its own. Those it
does not know are kept when it writes the file back, so several programs can share one file.

[`docs/ink_format.md`](docs/ink_format.md) describes the format.

## Install

```bash
uv add "inkfile @ git+https://github.com/InkSpireEditor/inkfile@v0.1.0"
```

It needs Python 3.12 or later, and PyYAML.

## Use

Read a file, change its body, and write everything else back as it was:

```python
import inkfile

document = inkfile.parse(text)
document.metadata   # {"title": "Example Title"}
document.body       # "The main text.\n"
document.sections   # every other section, by name, as text

text = inkfile.render(
    document.metadata, "Another text.\n", document.sections, header=document.header
)
```

`header=` keeps the comments and layout of the `meta` section while its values are unchanged.

Check a file, naming the sections and header keys your program knows:

```python
def check_title(value):
    if not isinstance(value, str):
        yield inkfile.ERROR, '"title" has to be text'

for problem in inkfile.check(
    text, sections=("notes",), keys={"title": check_title}, warn_unknown_keys=True
):
    print(problem.line, problem.level, problem.message)
```

Store something about a part of the body, under a hash:

```python
section = inkfile.render_keyed({inkfile.short_hash("Foo"): '{color: "red"}'})
entries, problems = inkfile.read_keyed(section)
```

Two things to know when reading a file from disk:

- Python's `Path.read_text` turns CRLF and a lone CR into LF. To keep line endings as they
  are, decode the bytes instead: `path.read_bytes().decode("utf-8")`.
- This library does not write files. It only returns their text.

## Development

```bash
uv sync
uv run pytest
uv run pylint --rcfile=.github/workflows/pylintrc --fail-under=9.5 inkfile
uv run ty check
```

## Licence

This project is released under the [PolyForm Noncommercial License 1.0.0](LICENSE). Any
noncommercial purpose is permitted, which the license spells out as including personal study,
hobby projects and use by charities, schools, public research organisations and government
bodies. It grants no license for commercial use, such as selling or hosting it as a product or
service. The `LICENSE` file is the terms; this paragraph is not.

It is provided *as is*, without warranty.
