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
    report: Comparison = {
        **marked.compare([entry["name"] for entry in found], journal_dir)
    }
    if report["unmirrored"]:
        newest = report["unmirrored"][-1]
        report["newest_unmirrored"] = next(
            entry for entry in found if entry["name"] == newest
        )
    return report
