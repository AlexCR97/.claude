"""
A ticket's proof comments: the ones `/sdlc:prove` posted, one per proof run.

The marker is defined in `proofs.md`. As a journal entry's, it is read
tolerantly of the whitespace a source may add around it, but must be the
comment's whole first line: a comment that merely quotes one is a human's.
"""

import re
from pathlib import Path
from typing import TypedDict

from .journal import Comment

MARKER = re.compile(r"sdlc-proof `(\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}Z)`")


class Proof(TypedDict):
    name: str
    proof: str


class Mirrored(TypedDict):
    written: list[str]
    kept: list[str]


def parse_text(text: str) -> Proof | None:
    text = (text or "").replace("\r\n", "\n").lstrip("\ufeff \t\n")
    first, _, rest = text.partition("\n")
    match = MARKER.fullmatch(first.strip())
    if not match:
        return None
    return Proof(name=f"{match.group(1)}.md", proof=rest.lstrip("\n").rstrip() + "\n")


def parse(comment: Comment) -> Proof | None:
    return parse_text(comment["text"])


def proofs(comments: list[Comment]) -> list[Proof]:
    """Every proof upstream, oldest first; a name posted twice counts once, as first posted."""
    found: dict[str, Proof] = {}
    for comment in comments:
        proof = parse(comment)
        if proof:
            found.setdefault(proof["name"], proof)
    return [found[name] for name in sorted(found)]


def mirror(comments: list[Comment], proofs_dir: Path) -> Mirrored:
    written: list[str] = []
    kept: list[str] = []
    for proof in proofs(comments):
        path = proofs_dir / proof["name"]
        if path.exists():
            kept.append(proof["name"])
            continue
        proofs_dir.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8", newline="\n") as file:
            file.write(proof["proof"])
        written.append(proof["name"])
    return {"written": written, "kept": kept}
