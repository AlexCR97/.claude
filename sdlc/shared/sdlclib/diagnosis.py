"""
A ticket's diagnosis comments: the ones `/sdlc:troubleshoot` posted, one per run.

The marker is defined in `diagnoses.md`, and read as `marked.py` says.
"""

import re
from pathlib import Path
from typing import TypedDict

from . import marked
from .marked import Comment, Compared, Mirrored

MARKER = re.compile(r"sdlc-diagnosis `(\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}Z)`")


class Diagnosis(TypedDict):
    name: str
    diagnosis: str


def parse_text(text: str) -> Diagnosis | None:
    found = marked.read(MARKER, text)
    if found is None:
        return None
    name, diagnosis = found
    return Diagnosis(name=f"{name}.md", diagnosis=diagnosis)


def parse(comment: Comment) -> Diagnosis | None:
    return parse_text(comment["text"])


def diagnoses(comments: list[Comment]) -> list[Diagnosis]:
    """Every diagnosis upstream, oldest first; a name posted twice counts once, as first posted."""
    return marked.oldest_first(
        (diagnosis["name"], diagnosis)
        for diagnosis in map(parse, comments)
        if diagnosis
    )


def compare(comments: list[Comment], diagnoses_dir: Path) -> Compared:
    return marked.compare(
        [found["name"] for found in diagnoses(comments)], diagnoses_dir
    )


def mirror(comments: list[Comment], diagnoses_dir: Path) -> Mirrored:
    return marked.mirror(
        ((found["name"], found["diagnosis"]) for found in diagnoses(comments)),
        diagnoses_dir,
    )
