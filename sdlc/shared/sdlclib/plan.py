"""
A remote ticket's plan upstream: one comment whose first line is the marker
`sdlc-plan`, followed by a blank line and the plan verbatim (`plan.md`).
"""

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
    marked = [comment_id for text, comment_id in zip(texts, ids, strict=True) if is_plan(text)]
    return min(marked) if marked else None


def body_of(text: str) -> str:
    """The plan a plan comment holds: everything after the marker line and the blank line under it."""
    rest = text.lstrip("\ufeff \t\r\n").partition("\n")[2]
    for blank in ("\r\n", "\n"):
        if rest.startswith(blank):
            return rest[len(blank) :]
    return rest
