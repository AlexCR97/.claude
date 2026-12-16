"""
`plan publish` and `journal post`: a remote ticket's plan and journal entries
are written upstream, then read back, so the local files only ever hold what
upstream holds.
"""

from pathlib import Path
from typing import NotRequired, TypedDict

from . import config as configuration
from . import fetch, journal, layout, plan, providers, pulls, resolve
from .errors import SdlcError


class PublishReport(TypedDict):
    ref: str
    ticket_dir: str
    comment: dict
    fetched: dict


def read_body(path: str) -> str:
    try:
        return Path(path).expanduser().read_text(encoding="utf-8")
    except OSError as error:
        raise SdlcError(f"{path}: cannot be read ({error})") from error


def locate_remote(
    reference_text: str,
    coordinate_arguments: list[str],
    context_text: str | None,
    cwd: Path,
) -> tuple[resolve.Found, dict[str, str]]:
    config = configuration.load()
    found = resolve.locate_existing(
        config,
        resolve.parse_reference(reference_text),
        coordinate_arguments,
        layout.parse_context(context_text),
        cwd,
    )
    ticket = found.ticket
    if not providers.load_manifest(ticket.source)["capabilities"]["writes_comments"]:
        raise SdlcError(
            f"{ticket.ref} is a {ticket.source} ticket, which has no upstream to write to",
            hint="A local ticket's plan is its plan.md.",
        )
    if not found.exists:
        raise SdlcError(
            f"{ticket.ref} is not in the store",
            hint=f"Bring it in first with `/sdlc:intake {ticket.ref}`.",
        )
    return found, fetch.upstream_coordinates(config, found)


def within_limit(fetcher, source: str, text: str) -> str:
    """The plan comment's text, refused before any write when the source would refuse it."""
    limit = getattr(fetcher, "MAX_COMMENT_LENGTH", None)
    if limit is not None and len(text) > limit:
        raise SdlcError(
            f"the plan is {len(text)} characters as posted; {source} accepts at most {limit} in a comment",
            hint="Shorten the plan's step bodies, then publish again.",
        )
    return text


def pin(fetcher, posted: dict) -> dict:
    """
    Pin a new plan comment where the source can, so it stays on top of the comments.

    A pin that fails leaves the plan published: it is still found by its
    marker, so the failure is reported rather than raised.
    """
    pin_comment = getattr(fetcher, "pin_comment", None)
    if pin_comment is None:
        return {}
    try:
        pin_comment(posted)
    except SdlcError as error:
        return {"pinned": False, "pin_error": error.message}
    return {"pinned": True}


# What a plan may be published over: only sdlc's own comments moved since the mirror.
PUBLISHABLE = ("unchanged", "journal_only", "journal_unmirrored")


def plan_comment(
    fetcher, found: resolve.Found, *, publishing: bool = False
) -> object | None:
    """
    The id of the ticket's plan comment as upstream holds it now, or None when it has none.

    `publishing` stops a plan from going out over a ticket whose content moved
    since it was mirrored: the plan was written against the old content.
    """
    ticket = found.ticket
    report, latest = fetch.assess(configuration.load(), found)
    if latest is None:
        raise SdlcError(
            f"{ticket.ref} has no current mirror to write against ({report['status']})",
            hint=f"Mirror it first with `sync {ticket.ref}`.",
        )
    if publishing and report["status"] not in PUBLISHABLE:
        raise SdlcError(
            f"{ticket.ref} changed upstream since it was mirrored ({report['status']})",
            hint=f"Refresh it with `sync {ticket.ref}`, revise the plan against it, and publish again.",
        )
    return plan.find(
        [comment["text"] for comment in fetcher.comments_of(latest)],
        fetcher.comment_ids(latest),
    )


def open_plan_comment(
    fetcher, ticket: layout.TicketDirectory, coordinates: dict[str, str], body: str
) -> dict:
    """Post the ticket's first plan comment, pinned where the source can pin."""
    text = within_limit(fetcher, ticket.source, plan.posted(plan.without_paths(body)))
    posted = fetcher.post_comment(ticket.id, coordinates, text)
    return {"id": posted["id"], "action": "created", **pin(fetcher, posted)}


def write_plan(found: resolve.Found, coordinates: dict[str, str], body: str) -> dict:
    """
    Post or edit the ticket's plan comment to hold `body`; the caller fetches the ticket back.

    Returns the comment written: its id, whether it was created or edited, and
    for a new one whether it was pinned.
    """
    ticket = found.ticket
    fetcher = providers.load_fetcher(ticket.source)
    existing = plan_comment(fetcher, found, publishing=True)
    if existing is None:
        return open_plan_comment(fetcher, ticket, coordinates, body)
    text = within_limit(fetcher, ticket.source, plan.posted(plan.without_paths(body)))
    fetcher.edit_comment(ticket.id, coordinates, existing, text)
    return {"id": existing, "action": "edited"}


def publish_plan(
    reference_text: str,
    *,
    body_path: str,
    coordinate_arguments: list[str],
    context_text: str | None,
    cwd: Path,
) -> PublishReport:
    body = read_body(body_path)
    found, coordinates = locate_remote(
        reference_text, coordinate_arguments, context_text, cwd
    )
    ticket = found.ticket
    return PublishReport(
        ref=ticket.ref,
        ticket_dir=str(ticket.dir),
        comment=write_plan(found, coordinates, body),
        fetched=fetch.fetch(reference_text, coordinate_arguments, context_text, cwd)[
            "fetched"
        ],
    )


class JournalPostReport(TypedDict):
    ref: str
    ticket_dir: str
    comment: dict
    plan: NotRequired[dict]
    journal: journal.Mirrored


def post_journal(
    reference_text: str,
    *,
    body_path: str,
    coordinate_arguments: list[str],
    context_text: str | None,
    cwd: Path,
) -> JournalPostReport:
    """
    Post one journal entry, in its posted form, and mirror it back into `journal/`.

    A ticket with no plan comment yet gets one first, holding its local plan or
    else a placeholder, so the plan is the first sdlc comment on the ticket
    whichever skill writes first.
    """
    body = read_body(body_path)
    if journal.parse(journal.Comment(text=body, author=None)) is None:
        raise SdlcError(
            f"{body_path}: does not open with a journal entry's marker line",
            hint="Its first line is `sdlc-journal-entry `{entry file name}`` (`journal.md`).",
        )
    found, coordinates = locate_remote(
        reference_text, coordinate_arguments, context_text, cwd
    )
    ticket = found.ticket
    fetcher = providers.load_fetcher(ticket.source)
    report: JournalPostReport = {
        "ref": ticket.ref,
        "ticket_dir": str(ticket.dir),
        "comment": {},
        "journal": {"written": [], "kept": []},
    }
    if plan_comment(fetcher, found) is None:
        # A plan written before plans lived upstream goes up in the placeholder's
        # place, with the pull requests its `pulls.md` recorded: the fetch back
        # makes the plan comment the only source of `plan.md`.
        local = ticket.dir / "plan.md"
        first = plan.PLACEHOLDER
        if local.is_file():
            first = local.read_text(encoding="utf-8")
            unlisted = [
                url
                for url in pulls.recorded(ticket.dir / "pulls.md")
                if url not in pulls.listed(local)
            ]
            if unlisted:
                first = pulls.with_urls(first, unlisted)
        report["plan"] = open_plan_comment(fetcher, ticket, coordinates, first)
    report["comment"] = {"id": fetcher.post_comment(ticket.id, coordinates, body)["id"]}
    if "plan" in report:
        # The plan comment is new to the mirror, so the whole ticket is read
        # back: a journal-only read would leave the next writer seeing it as
        # a plan edited elsewhere.
        report["journal"] = fetch.fetch(
            reference_text, coordinate_arguments, context_text, cwd
        )["fetched"]["journal"]
        (ticket.dir / "pulls.md").unlink(missing_ok=True)
    else:
        report["journal"] = fetch.mirror_journal(
            reference_text, coordinate_arguments, context_text, cwd
        )["journal"]
    return report
