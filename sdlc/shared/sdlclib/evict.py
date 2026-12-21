"""
`evict`: list the delivered remote tickets in a scope, and with `--apply`
delete exactly the batch the listing named.

A remote ticket's directory is a cache that `fetch` rebuilds, so once its
work is delivered nothing is lost but this machine's session artifacts. A
local ticket's directory is its only home, so it is never a candidate.
Nothing here writes upstream, and the listing writes nothing at all.

The ticket worktrees its plan names go only under `--worktrees`, their own
yes, and only when nothing in them is lost: clean, and pushed. A branch goes
only when a pull request it heads merged; a remote branch is never touched.
"""

import hashlib
import json
import os
import shutil
import stat
from pathlib import Path
from typing import TypedDict

from . import archive, fetch, guard, providers, pulls, resolve, sync
from . import config as configuration
from . import plan as plans
from .config import Config
from .errors import EXIT_NOT_FOUND, SdlcError
from .layout import TicketDirectory


class Worktree(TypedDict):
    repository: str
    branch: str
    path: str
    removable: bool
    reason: str
    branch_deletable: bool


class Listed(TypedDict):
    ticket: str
    reason: str
    worktrees: list[Worktree]


class Skipped(TypedDict):
    ticket: str
    error: str


class EvictReport(TypedDict):
    scope: archive.ScopeRecord
    delivered: list[Listed]
    held_back: list[Listed]
    gone: list[Listed]
    skipped: list[Skipped]
    digest: str
    applied: bool
    evicted: list[str]
    worktrees_removed: list[str]
    branches_deleted: list[str]


class Gone(Exception):
    """The ticket's own read answered that it does not exist upstream."""


def verdict(
    config: Config, ticket: TicketDirectory
) -> tuple[bool, str, fetch.CheckReport]:
    """
    `sync`'s verdict on the ticket as upstream holds it now, read without
    writing the mirror, and the revision check it was read with.
    """
    found = resolve.Found(ticket, True, None, {})
    try:
        checked, latest = fetch.assess(config, found)
    except SdlcError as error:
        if error.code == EXIT_NOT_FOUND:
            raise Gone(error.message) from error
        raise
    if latest is None:
        reason = checked.get("reason", f"{ticket.ref} has no mirror to judge")
        return False, reason, checked
    _, lines, _ = sync.refresh_pulls(found, latest, [])
    final, reason = sync.judge(found, latest, lines)
    return final, reason, checked


def held_back_by(ticket: TicketDirectory, checked: fetch.CheckReport) -> str | None:
    """Why the ticket holds what eviction would lose, or None when its directory is all cache."""
    if checked["status"] == "journal_unmirrored":
        return (
            "a journal entry posted elsewhere is not mirrored here (journal_unmirrored)"
        )
    path = ticket.dir / "plan.md"
    if not path.is_file():
        return None
    published = fetch.plan_in_mirror(providers.load_fetcher(ticket.source), ticket.dir)
    if published is None:
        return "plan.md has never been published as the plan comment"
    if plans.is_hand_edited(path.read_text(encoding="utf-8"), [published]):
        return "plan.md was edited by hand and the edit is not in the plan comment"
    return None


def digest_of(tickets: list[str]) -> str:
    """What `--apply` is given back, so it deletes the batch the listing showed and no other."""
    text = json.dumps(sorted(tickets))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def removable(directory: Path) -> tuple[bool, str]:
    """Whether removing the worktree loses nothing: a linked worktree, clean, with every commit pushed."""
    _, git_dir = guard.git(directory, "rev-parse", "--absolute-git-dir")
    _, common = guard.git(
        directory, "rev-parse", "--path-format=absolute", "--git-common-dir"
    )
    if Path(git_dir) == Path(common):
        return False, "the main worktree of its repository"
    _, changes = guard.git(directory, "status", "--porcelain")
    if changes:
        return False, "it has uncommitted changes"
    if guard.git(directory, "rev-parse", "--abbrev-ref", "@{upstream}")[0] != 0:
        return False, "its branch has no upstream, so its commits are not pushed"
    _, ahead = guard.git(directory, "rev-list", "--count", "@{upstream}..HEAD")
    if ahead != "0":
        return False, f"{ahead} commits are not pushed"
    return True, "clean, and pushed to its upstream"


def merged(directory: Path, branch: str, product) -> bool:
    """Whether a pull request the branch heads merged; a host that cannot answer keeps the branch."""
    located = sync.locate(directory, branch, product)
    if isinstance(located, sync.NotLocated):
        return False
    try:
        lines = located.host.pulls_headed_by(located.place, branch)
    except SdlcError:
        return False
    return any(line["status"].startswith("merged") for line in lines)


def worktrees_of(ticket: TicketDirectory) -> list[Worktree]:
    """The ticket worktrees on this machine that the plan's Workspace names, found as `sync` finds them."""
    product = ticket.product
    effective = configuration.load().effective(product.namespace, product.name)
    roots = effective.get("scan_roots") or []
    worktree_root = effective.get("worktree_root")
    found: list[Worktree] = []
    for row in pulls.workspace_branches(ticket.dir / "plan.md"):
        branch = row["branch"]
        listed = Path(row["path"]) if row["path"] else None
        directory = (
            listed
            if listed and listed.is_dir()
            else sync.ticket_worktree(row["repository"], branch, worktree_root)
            or sync.clone_of(row["repository"], roots)
        )
        if directory is None:
            continue
        code, current = guard.git(directory, "branch", "--show-current")
        if code != 0 or current != branch:
            continue
        can_remove, reason = removable(directory)
        found.append(
            {
                "repository": row["repository"],
                "branch": branch,
                "path": str(directory),
                "removable": can_remove,
                "reason": reason,
                "branch_deletable": can_remove and merged(directory, branch, product),
            }
        )
    return found


def remove_worktree(worktree: Worktree) -> tuple[bool, bool]:
    """Removes the worktree, then its branch when it may go; whether each happened."""
    directory = Path(worktree["path"])
    _, common = guard.git(
        directory, "rev-parse", "--path-format=absolute", "--git-common-dir"
    )
    main = Path(common).parent
    if guard.git(main, "worktree", "remove", str(directory))[0] != 0:
        return False, False
    if not worktree["branch_deletable"]:
        return True, False
    # A squash merge leaves the branch unmerged to git, so `-d` would refuse
    # what the host already reported merged.
    return True, guard.git(main, "branch", "-D", worktree["branch"])[0] == 0


def writable(function, path: str, _error: BaseException) -> None:
    """Clears a read-only mark Windows refuses to delete through, then deletes again."""
    os.chmod(path, stat.S_IWRITE)
    function(path)


def remove(ticket: TicketDirectory) -> None:
    """The ticket's whole directory, then its source directory when nothing else is left in it."""
    shutil.rmtree(ticket.dir, onexc=writable)
    source_dir: Path = ticket.dir.parent
    if source_dir.is_dir() and not any(source_dir.iterdir()):
        source_dir.rmdir()


def evict(
    scope_text: str | None,
    context_text: str | None,
    *,
    apply: bool = False,
    digest: str | None = None,
    include: list[str] | None = None,
    worktrees: bool = False,
) -> EvictReport:
    config = configuration.load()
    scope = archive.parse_scope(scope_text, context_text)
    delivered: list[Listed] = []
    held_back: list[Listed] = []
    gone: list[Listed] = []
    skipped: list[Skipped] = []
    chosen: list[TicketDirectory] = []
    named = set(include or [])
    for ticket in scope.tickets:
        if not providers.is_remote(ticket.source):
            continue
        try:
            final, reason, checked = verdict(config, ticket)
        except Gone as answer:
            gone.append(
                {
                    "ticket": ticket.qualified,
                    "reason": str(answer),
                    "worktrees": worktrees_of(ticket),
                }
            )
            chosen.append(ticket)
            continue
        except SdlcError as error:
            skipped.append({"ticket": ticket.qualified, "error": error.message})
            continue
        if not final:
            continue
        held = held_back_by(ticket, checked)
        if held:
            held_back.append(
                {
                    "ticket": ticket.qualified,
                    "reason": held,
                    "worktrees": worktrees_of(ticket),
                }
            )
            if ticket.qualified in named:
                chosen.append(ticket)
            continue
        delivered.append(
            {
                "ticket": ticket.qualified,
                "reason": reason,
                "worktrees": worktrees_of(ticket),
            }
        )
        chosen.append(ticket)
    listed = digest_of([found["ticket"] for found in delivered + gone])
    if apply and digest != listed:
        raise SdlcError(
            "the batch changed since it was listed; nothing was evicted",
            hint="List again, and pass the new digest once the batch is confirmed.",
        )
    evicted: list[str] = []
    worktrees_removed: list[str] = []
    branches_deleted: list[str] = []
    found = {
        entry["ticket"]: entry["worktrees"] for entry in delivered + gone + held_back
    }
    if apply:
        for ticket in chosen:
            for worktree in found[ticket.qualified] if worktrees else []:
                if not worktree["removable"]:
                    continue
                gone_worktree, gone_branch = remove_worktree(worktree)
                if gone_worktree:
                    worktrees_removed.append(worktree["path"])
                if gone_branch:
                    branches_deleted.append(worktree["branch"])
            remove(ticket)
            evicted.append(ticket.qualified)
    return {
        "scope": scope.as_dict(),
        "delivered": delivered,
        "held_back": held_back,
        "gone": gone,
        "skipped": skipped,
        "digest": listed,
        "applied": apply,
        "evicted": evicted,
        "worktrees_removed": worktrees_removed,
        "branches_deleted": branches_deleted,
    }
