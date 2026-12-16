"""
A remote ticket's plan upstream: one comment whose first line is the marker
`sdlc-plan`, followed by a blank line and the plan verbatim (`plan.md`).
"""

import re
from typing import TypeVar

from . import journal

Item = TypeVar("Item")

MARKER = "sdlc-plan"

# What the plan comment holds when a journal entry is posted before any plan exists.
PLACEHOLDER = "No plan yet.\n"


def posted(body: str) -> str:
    return f"{MARKER}\n\n{body}"


def is_plan(text: str | None) -> bool:
    """Whether a comment is the plan: its first line is the marker and nothing else, as `journal.parse` reads its marker."""
    first = (text or "").replace("\r\n", "\n").lstrip("\ufeff \t\n").partition("\n")[0]
    return first.strip() == MARKER


def find(texts: list[str], ids: list) -> object | None:
    """The id of the plan comment: the oldest one marked, should a second ever have been posted."""
    marked = [
        comment_id for text, comment_id in zip(texts, ids, strict=True) if is_plan(text)
    ]
    return min(marked) if marked else None


def text_of(texts: list[str], ids: list) -> str | None:
    """The plan comment's text, as `find` picks it, or None when there is none."""
    found = find(texts, ids)
    if found is None:
        return None
    return next(
        text for text, comment_id in zip(texts, ids, strict=True) if comment_id == found
    )


def without_sdlc(items: list[Item], comments: list[journal.Comment]) -> list[Item]:
    """The items whose comment is neither a journal entry nor a plan: what a person wrote."""
    return [
        item
        for item, comment in zip(items, comments, strict=True)
        if not journal.parse(comment) and not is_plan(comment["text"])
    ]


def body_of(text: str) -> str:
    """The plan a plan comment holds: everything after the marker line and the blank line under it."""
    rest = text.lstrip("\ufeff \t\r\n").partition("\n")[2]
    for blank in ("\r\n", "\n"):
        if rest.startswith(blank):
            return rest[len(blank) :]
    return rest


# The Workspace tables that hold nothing but this machine's absolute paths.
MACHINE_TABLES = ("### Scan roots", "### Plain directories")


def without_paths(text: str) -> str:
    """
    The plan with no absolute path of this machine in its Workspace.

    Paths differ between machines and a remote ticket's plan is read on all of
    them, often in public, so the Scan roots and Plain directories tables go
    and the Worktrees table loses its Path column; each machine finds the
    worktree by repository and branch.
    """
    workspace = re.search(
        r"^## Workspace[ \t]*$(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL
    )
    if workspace is None:
        return text
    inner = workspace.group(1)
    for heading in MACHINE_TABLES:
        inner = re.sub(
            rf"^{re.escape(heading)}[ \t]*$.*?(?=^#{{2,3}} |\Z)",
            "",
            inner,
            flags=re.MULTILINE | re.DOTALL,
        )
    worktrees = re.search(
        r"^### Worktrees[ \t]*$(.*?)(?=^#{2,3} |\Z)", inner, re.MULTILINE | re.DOTALL
    )
    if worktrees is not None:
        lines = worktrees.group(1).split("\n")
        table = [i for i, line in enumerate(lines) if line.lstrip().startswith("|")]
        header = (
            [cell.strip() for cell in lines[table[0]].strip().strip("|").split("|")]
            if table
            else []
        )
        if "Path" in header:
            column = header.index("Path")
            for i in table:
                cells = [
                    cell.strip() for cell in lines[i].strip().strip("|").split("|")
                ]
                del cells[column]
                if all(set(cell) <= set("-:") and cell for cell in cells):
                    cells = ["---"] * len(cells)
                lines[i] = "| " + " | ".join(cells) + " |"
            inner = (
                inner[: worktrees.start(1)]
                + "\n".join(lines)
                + inner[worktrees.end(1) :]
            )
    return text[: workspace.start(1)] + inner + text[workspace.end(1) :]
