"""
A remote ticket's journal upstream: the comments `checkpoint` posted, one per entry.

The marker is defined in `journal.md`, and read as `marked.py` says.
"""

import re
from pathlib import Path
from typing import NotRequired, TypedDict

from . import marked
from .marked import Comment, Item, Mirrored

MARKER = re.compile(r"sdlc-journal-entry `(\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}Z\.md)`")


class Entry(TypedDict):
    name: str
    entry: str
    author: str | None


class Comparison(TypedDict):
    upstream: list[str]
    unmirrored: list[str]
    newest_unmirrored: NotRequired[Entry]


def parse(comment: Comment) -> Entry | None:
    found = marked.read(MARKER, comment["text"])
    if found is None:
        return None
    name, entry = found
    return Entry(name=name, entry=entry, author=comment["author"])


def entries(comments: list[Comment]) -> list[Entry]:
    """Every entry upstream, oldest first; a name posted twice counts once, as first posted."""
    return marked.oldest_first(
        (entry["name"], entry) for entry in map(parse, comments) if entry
    )


def without_entries(items: list[Item], comments: list[Comment]) -> list[Item]:
    """The items whose comment is not a journal entry; `comments` holds each item's comment, in order."""
    return [
        item
        for item, comment in zip(items, comments, strict=True)
        if not parse(comment)
    ]


def mirror(comments: list[Comment], journal_dir: Path) -> Mirrored:
    return marked.mirror(
        ((entry["name"], entry["entry"]) for entry in entries(comments)), journal_dir
    )


def compare(comments: list[Comment], journal_dir: Path) -> Comparison:
    found = entries(comments)
    names = [entry["name"] for entry in found]
    unmirrored = marked.missing(names, journal_dir)
    report: Comparison = {"upstream": names, "unmirrored": unmirrored}
    if unmirrored:
        report["newest_unmirrored"] = found[names.index(unmirrored[-1])]
    return report
