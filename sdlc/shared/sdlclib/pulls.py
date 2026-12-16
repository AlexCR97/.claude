"""
The pull requests that deliver a ticket: the plan's `## Pull requests`
section, which lists their URLs, and the Workspace branches they are found
from. Their statuses are read live on every `sync`, never stored.
"""

import re
from pathlib import Path
from typing import TypedDict

URL = re.compile(r"^\s*[-*]\s+<?(?P<url>https?://[^\s>)]+)>?\s*$")


class Line(TypedDict):
    label: str
    url: str
    status: str


SECTION = re.compile(
    r"^## Pull requests[ \t]*\n(.*?)(?=^#{1,2} |\Z)", re.MULTILINE | re.DOTALL
)
NONE_YET = "None yet."


def section(plan_text: str) -> str | None:
    """The `## Pull requests` section's body, or None when the plan has none."""
    found = SECTION.search(plan_text)
    return found.group(1) if found else None


def with_urls(plan_text: str, urls: list[str]) -> str:
    """
    The plan with `urls` added to the end of its `## Pull requests` section.

    A plan without the section gets one before its Decisions, Prerequisites
    or first phase, where the plan template puts it.
    """
    added = [f"- {url}" for url in urls]
    found = SECTION.search(plan_text)
    if found:
        kept = [line for line in found.group(1).split("\n") if line.strip() != NONE_YET]
        body = "\n".join(
            [line for line in ["\n".join(kept).strip("\n"), *added] if line]
        )
        rest = plan_text[found.end() :]
        return f"{plan_text[: found.start()]}## Pull requests\n\n{body}\n" + (
            "\n" + rest if rest else ""
        )
    block = "## Pull requests\n\n" + "\n".join(added) + "\n\n"
    after = re.search(
        r"^## (?:Decisions|Prerequisites|Phase )", plan_text, re.MULTILINE
    )
    if after:
        return plan_text[: after.start()] + block + plan_text[after.start() :]
    return plan_text.rstrip("\n") + "\n\n" + block.rstrip("\n") + "\n"


RECORDED = re.compile(r"\]\((https?://[^)\s]+)\)")


def recorded(pulls_md: Path) -> list[str]:
    """The pull request URLs of a `pulls.md` from before plans listed them, in order, once each."""
    if not pulls_md.is_file():
        return []
    return list(dict.fromkeys(RECORDED.findall(pulls_md.read_text(encoding="utf-8"))))


def listed(plan: Path) -> list[str]:
    """The URLs the plan's `## Pull requests` section lists, in order."""
    if not plan.is_file():
        return []
    body = section(plan.read_text(encoding="utf-8")) or ""
    return [match["url"] for match in map(URL.match, body.splitlines()) if match]


TABLE_ROW = re.compile(r"^\s*\|(.*)\|\s*$")


class Row(TypedDict):
    repository: str
    branch: str
    path: str | None


def workspace_branches(plan: Path) -> list[Row]:
    """
    Each worktree the plan's Workspace lists, from its Worktrees table.

    A published plan names a worktree by repository and branch only, since
    paths differ between machines; a path is kept when the table has one.
    """
    if not plan.is_file():
        return []
    worktrees = re.search(
        r"^### Worktrees\s*$(.*?)(?=^#{1,3} |\Z)",
        plan.read_text(encoding="utf-8"),
        re.MULTILINE | re.DOTALL,
    )
    if not worktrees:
        return []
    rows = [
        [cell.strip().strip("`").strip() for cell in match.group(1).split("|")]
        for match in map(TABLE_ROW.match, worktrees.group(1).splitlines())
        if match
    ]
    if not rows:
        return []
    header = [cell.casefold() for cell in rows[0]]
    if "branch" not in header or "repository" not in header:
        return []
    column = {
        name: header.index(name)
        for name in ("repository", "branch", "path")
        if name in header
    }
    found: list[Row] = []
    for row in rows[1:]:
        if len(row) != len(header) or set(row[column["branch"]]) <= set("-: "):
            continue
        path = row[column["path"]] if "path" in column else ""
        found.append(
            Row(
                repository=row[column["repository"]],
                branch=row[column["branch"]],
                path=path if path not in ("", "-") else None,
            )
        )
    return found
