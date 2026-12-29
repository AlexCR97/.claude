"""
A remote ticket's plan upstream: one comment whose first line is the marker
`sdlc-plan`, followed by a blank line and the plan verbatim (`plan.md`).
"""

import re
from typing import TypeVar

from . import diagnosis, journal, proof

Item = TypeVar("Item")

MARKER = "sdlc-plan"

# What the plan comment holds when a journal entry is posted before any plan exists.
PLACEHOLDER = "No plan yet.\n"

# A Progress row of a numbered phase: its name, with or without its anchor link,
# and its status in the last cell, since older plans have an Estimate column too.
PHASE_ROW = re.compile(
    r"^\|\s*\[?(?P<name>Phase \d+[^\]|]*?)\]?(?:\([^)]*\))?\s*\|.*\|\s*(?P<status>[^|\n]*?)\s*\|\s*$",
    re.MULTILINE,
)


def unfinished_phases(text: str) -> list[str]:
    """
    Each numbered phase whose Progress row is not `[x] Done`, as `{name} ({status})`.

    The Prerequisites row is left out: it is often never ticked on work that was delivered.
    """
    return [
        f"{row['name']} ({row['status']})"
        for row in PHASE_ROW.finditer(text)
        if not row["status"].startswith("[x]")
    ]


def posted(body: str) -> str:
    return f"{MARKER}\n\n{body}"


def comment_of(body: str) -> str:
    """The plan comment that holds `body`, as every write of it sends it."""
    return posted(without_paths(without_warning(body)))


def warned(url: str, body: str) -> str:
    """
    The plan as a remote ticket's `plan.md` holds it: under a warning that the
    file only mirrors the plan comment, so an edit made in it never reaches it.
    """
    return (
        "> [!WARNING]\n"
        f"> Local copy of this ticket's plan comment: {url}. Do not edit it:"
        " `fetch` overwrites this file.\n"
        "> Change the plan with `/sdlc:plan`, or with `plan publish`.\n"
        "\n"
        f"{body}"
    )


# Matched by its alert line and opening phrase, not its whole text, so a mirror
# written under an older wording loses it too, while a plan that opens with an
# alert of its own keeps that.
WARNING = re.compile(
    r"\A\ufeff?> \[!WARNING\]\r?\n> Local copy of[^\n]*\n(?:>[^\n]*\n)*(?:\r?\n)*"
)


def without_warning(text: str) -> str:
    """`text` without the warning a remote ticket's `plan.md` opens with."""
    return WARNING.sub("", text, count=1)


def is_hand_edited(mirror: str, candidates: list[str | None]) -> bool:
    """
    Whether a remote ticket's `plan.md` holds an edit none of `candidates` does.

    Each is compared as a write of the plan comment would send it, so the
    warning, this machine's paths, line endings and trailing whitespace,
    which a tracker may trim on the round trip, tell nothing apart.
    """

    def as_sent(text: str) -> str:
        sent = without_paths(without_warning(text.replace("\r\n", "\n")))
        return "\n".join(line.rstrip() for line in sent.strip().split("\n"))

    return as_sent(mirror) not in {
        as_sent(candidate) for candidate in candidates if candidate is not None
    }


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
    """The items whose comment is neither a journal entry, a proof, a diagnosis nor a plan: what a person wrote."""
    return [
        item
        for item, comment in zip(items, comments, strict=True)
        if not journal.parse(comment)
        and not proof.parse(comment)
        and not diagnosis.parse(comment)
        and not is_plan(comment["text"])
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


# An absolute Windows path, or a file URL to one; the lookbehind keeps `https:/`
# and similar schemes from reading as a drive letter.
DRIVE_PATH = r"(?:file:///)?(?<![A-Za-z0-9])[A-Za-z]:[\\/]"
PATH_TOKEN = re.compile(DRIVE_PATH + r"[^\s`'\"<>|()\[\]]*")
FILE_LINK = re.compile(r"\[([^\]\n]*)\]\(file:///[^)\n]*\)")
CODE_SPAN = re.compile(r"`([^`\n]*)`")


def without_paths(text: str) -> str:
    """
    The plan with no absolute path of this machine in it.

    Paths differ between machines and a remote ticket's plan is read on all of
    them, often in public. The Scan roots and Plain directories tables go and
    the Worktrees table loses its Path column, since each machine finds the
    worktree by repository and branch; any other path is cut to its last
    segment, which still names the repository, worktree or file it meant.
    """
    return redacted(without_machine_tables(text))


def last_segment(path: str) -> str:
    return re.split(r"[\\/]+", path.rstrip("\\/"))[-1] if ":" in path else path


def redacted(text: str) -> str:
    """`text` with each absolute path cut to its last segment and each file link reduced to its text."""

    def tokens(part: str) -> str:
        return PATH_TOKEN.sub(lambda match: last_segment(match.group(0)), part)

    def span(match: re.Match) -> str:
        inside = match.group(1)
        # A span that opens with a path holds only that path, spaces included.
        if re.match(DRIVE_PATH, inside):
            return f"`{last_segment(inside)}`"
        return f"`{tokens(inside)}`"

    text = FILE_LINK.sub(r"\1", text)
    pieces: list[str] = []
    position = 0
    for match in CODE_SPAN.finditer(text):
        pieces += [tokens(text[position : match.start()]), span(match)]
        position = match.end()
    return "".join(pieces) + tokens(text[position:])


def without_machine_tables(text: str) -> str:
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
