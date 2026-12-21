"""
`evict`: list the delivered remote tickets in a scope, and with `--apply`
delete exactly the batch the listing named.

A remote ticket's directory is a cache that `fetch` rebuilds, so once its
work is delivered nothing is lost but this machine's session artifacts. A
local ticket's directory is its only home, so it is never a candidate.
Nothing here writes upstream, and the listing writes nothing at all.
"""

import hashlib
import json
import os
import shutil
import stat
from pathlib import Path
from typing import TypedDict

from . import archive, fetch, providers, resolve, sync
from . import config as configuration
from . import plan as plans
from .config import Config
from .errors import EXIT_NOT_FOUND, SdlcError
from .layout import TicketDirectory


class Listed(TypedDict):
    ticket: str
    reason: str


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
            gone.append({"ticket": ticket.qualified, "reason": str(answer)})
            chosen.append(ticket)
            continue
        except SdlcError as error:
            skipped.append({"ticket": ticket.qualified, "error": error.message})
            continue
        if not final:
            continue
        held = held_back_by(ticket, checked)
        if held:
            held_back.append({"ticket": ticket.qualified, "reason": held})
            if ticket.qualified in named:
                chosen.append(ticket)
            continue
        delivered.append({"ticket": ticket.qualified, "reason": reason})
        chosen.append(ticket)
    listed = digest_of([found["ticket"] for found in delivered + gone])
    if apply and digest != listed:
        raise SdlcError(
            "the batch changed since it was listed; nothing was evicted",
            hint="List again, and pass the new digest once the batch is confirmed.",
        )
    evicted: list[str] = []
    if apply:
        for ticket in chosen:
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
    }
