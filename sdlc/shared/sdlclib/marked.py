"""
Comments sdlc posts behind a marker line, and their mirror as files.

A journal entry, a proof and a diagnosis are each one comment whose whole
first line is a marker naming it. A comment is read tolerantly of the
whitespace a source may add around it (a BOM, blank lines, CRLF), but a
comment that merely quotes a marker is a human's.
"""

import re
from collections.abc import Iterable
from pathlib import Path
from typing import TypedDict, TypeVar


class Comment(TypedDict):
    text: str
    author: str | None


class Mirrored(TypedDict):
    written: list[str]
    kept: list[str]


class Compared(TypedDict):
    upstream: list[str]
    unmirrored: list[str]


Item = TypeVar("Item")


def read(marker: re.Pattern[str], text: str | None) -> tuple[str, str] | None:
    """The name `marker` captures and the body under it, or None when the first line is not the marker."""
    text = (text or "").replace("\r\n", "\n").lstrip("\ufeff \t\n")
    first, _, rest = text.partition("\n")
    match = marker.fullmatch(first.strip())
    if not match:
        return None
    return match.group(1), rest.lstrip("\n").rstrip() + "\n"


def oldest_first(named: Iterable[tuple[str, Item]]) -> list[Item]:
    """Every item by its name, which is a time; a name posted twice counts once, as first posted."""
    found: dict[str, Item] = {}
    for name, item in named:
        found.setdefault(name, item)
    return [found[name] for name in sorted(found)]


def compare(names: list[str], directory: Path) -> Compared:
    """The names upstream, and those the directory does not mirror yet."""
    return {
        "upstream": names,
        "unmirrored": [name for name in names if not (directory / name).exists()],
    }


def mirror(files: Iterable[tuple[str, str]], directory: Path) -> Mirrored:
    """Write each file the directory lacks; one already there is never overwritten."""
    written: list[str] = []
    kept: list[str] = []
    for name, text in files:
        path = directory / name
        if path.exists():
            kept.append(name)
            continue
        directory.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8", newline="\n") as file:
            file.write(text)
        written.append(name)
    return {"written": written, "kept": kept}
