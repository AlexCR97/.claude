"""
`plan publish`, `journal post`, `proof post` and `diagnosis post`: a remote
ticket's plan, journal entries, proofs and diagnoses are written upstream, then
read back, so the local files only ever hold what upstream holds.
"""

import re
from pathlib import Path
from typing import NotRequired, TypedDict

from . import config as configuration
from . import (
    diagnosis,
    fetch,
    journal,
    layout,
    marked,
    plan,
    proof,
    providers,
    pulls,
    resolve,
)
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
ONLY_SDLC_MOVED = PUBLISHABLE


def plan_comment(
    fetcher, found: resolve.Found, *, publishing: bool = False
) -> object | None:
    """
    The id of the ticket's plan comment as upstream holds it now, or None when it has none.

    `publishing` stops a plan from going out over a ticket whose content moved
    since it was mirrored: the plan was written against the old content.
    """
    _, latest = upstream_now(found, publishing=publishing)
    return plan.find(
        [comment["text"] for comment in fetcher.comments_of(latest)],
        fetcher.comment_ids(latest),
    )


def upstream_now(found: resolve.Found, *, publishing: bool = False) -> tuple[str, dict]:
    """The revision check's status, and the ticket as upstream holds it now: the mirror, or the live ticket when it moved."""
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
    return report["status"], latest


def open_plan_comment(
    fetcher, ticket: layout.TicketDirectory, coordinates: dict[str, str], body: str
) -> dict:
    """Post the ticket's first plan comment, pinned where the source can pin."""
    text = within_limit(fetcher, ticket.source, plan.comment_of(body))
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
    text = within_limit(fetcher, ticket.source, plan.comment_of(body))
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


PULL = re.compile(r"(?P<owner>[\w.-]+)/(?P<repository>[\w.-]+)#(?P<number>[1-9]\d*)")


class Image(TypedDict):
    alt: str
    reference: str
    path: str
    name: str


def images_of(body: str, proof_dir: Path) -> list[Image]:
    """
    Each image `body` references by path, once, refused before any write when the directory lacks it.

    Only files inside the directory are uploaded, and their names are unique,
    since a local ticket keeps them side by side.
    """
    found: dict[str, Image] = {}
    names: dict[str, str] = {}
    root = proof_dir.resolve()
    for match in proof.IMAGE.finditer(body):
        reference = match["target"]
        path = (root / reference).resolve()
        if not path.is_relative_to(root):
            raise SdlcError(
                f"comment.md references {reference}, which is outside {proof_dir}",
                hint="Put the image beside comment.md, or drop its reference.",
            )
        if not path.is_file():
            raise SdlcError(
                f"comment.md references {reference}, which {proof_dir} does not hold",
                hint="Put the image beside comment.md, or drop its reference.",
            )
        if names.setdefault(path.name, reference) != reference:
            raise SdlcError(
                f"comment.md references two images named {path.name}: "
                f"{names[path.name]} and {reference}",
                hint="Give each image its own file name.",
            )
        found.setdefault(
            reference,
            Image(alt=match["alt"], reference=reference, path=str(path), name=path.name),
        )
    return list(found.values())


def read_proof(proof_dir: Path) -> tuple[str, proof.Proof, list[Image]]:
    body = read_body(str(proof_dir / "comment.md"))
    parsed = proof.parse_text(body)
    if parsed is None:
        raise SdlcError(
            f"{proof_dir / 'comment.md'}: does not open with a proof's marker line",
            hint="Its first line is `sdlc-proof `{YYYY-MM-DDTHH-MM-SSZ}`` (`proofs.md`).",
        )
    return body, parsed, images_of(body, proof_dir)


class ProofPostReport(TypedDict):
    ref: str
    comment: dict
    attached: list[str]
    dropped: list[dict]
    ticket_dir: NotRequired[str]
    plan: NotRequired[dict]
    proofs: NotRequired[proof.Mirrored]


def post_proof(
    reference_text: str | None,
    *,
    proof_dir: str,
    pull: str | None,
    coordinate_arguments: list[str],
    context_text: str | None,
    cwd: Path,
) -> ProofPostReport:
    """
    Post one proof directory as one comment, its images attached, and mirror it back.

    The directory is never changed, so a failed post leaves it ready to post
    again with the same command.
    """
    directory = Path(proof_dir).expanduser().resolve()
    body, parsed, images = read_proof(directory)
    if pull:
        return post_proof_on_pull(pull, reference_text, directory, body, images)
    if not reference_text:
        raise SdlcError("proof post takes a ticket reference, or --pr for a pull request")
    local = local_ticket(reference_text, coordinate_arguments, context_text, cwd)
    if local is not None:
        return keep_local_proof(local, parsed, images)
    found, coordinates = locate_remote(
        reference_text, coordinate_arguments, context_text, cwd
    )
    ticket = found.ticket
    fetcher = providers.load_fetcher(ticket.source)
    status, latest = upstream_now(found)
    if parsed["name"] in [item["name"] for item in proof.proofs(fetcher.comments_of(latest))]:
        raise proof_already_held(ticket, parsed["name"])
    opened = open_missing_plan(fetcher, ticket, coordinates, latest)
    posted = fetcher.post_proof(ticket.id, coordinates, body, images, directory)
    report = ProofPostReport(
        ref=ticket.ref,
        ticket_dir=str(ticket.dir),
        comment=comment_of(posted),
        attached=posted["attached"],
        dropped=posted["dropped"],
    )
    if opened is not None:
        report["plan"] = opened
    if status in ONLY_SDLC_MOVED:
        # The whole ticket is read back, not only `proofs/`: a new plan comment
        # must reach the mirror, and `pr` links each verdict through the
        # comment the mirror now holds.
        fetched = fetch.fetch(reference_text, coordinate_arguments, context_text, cwd)
        report["proofs"] = fetched["fetched"]["proofs"]
    else:
        # Content that moved upstream is left for the next sync to report.
        report["proofs"] = fetch.mirror_proofs(
            reference_text, coordinate_arguments, context_text, cwd
        )
    return report


def proof_already_held(ticket: layout.TicketDirectory, name: str) -> SdlcError:
    return SdlcError(
        f"{ticket.ref} already holds the proof {name.removesuffix('.md')}",
        hint="A proof is posted once; a rerun of the proof posts a new directory.",
    )


def open_missing_plan(
    fetcher, ticket: layout.TicketDirectory, coordinates: dict[str, str], latest: dict
) -> dict | None:
    """Post the placeholder plan when the ticket has no plan comment, so the plan stays its first sdlc comment."""
    plan_id = plan.find(
        [comment["text"] for comment in fetcher.comments_of(latest)],
        fetcher.comment_ids(latest),
    )
    if plan_id is not None:
        return None
    return open_plan_comment(fetcher, ticket, coordinates, plan.PLACEHOLDER)


def comment_of(posted: dict) -> dict:
    return {"id": posted["id"], **({"url": posted["url"]} if posted.get("url") else {})}


def local_ticket(
    reference_text: str,
    coordinate_arguments: list[str],
    context_text: str | None,
    cwd: Path,
) -> layout.TicketDirectory | None:
    """The ticket when it is local and in the store; None when it lives upstream."""
    found = resolve.locate_existing(
        configuration.load(),
        resolve.parse_reference(reference_text),
        coordinate_arguments,
        layout.parse_context(context_text),
        cwd,
    )
    if providers.load_manifest(found.ticket.source)["capabilities"]["writes_comments"]:
        return None
    if not found.exists:
        raise SdlcError(f"{found.ticket.ref} is not in the store")
    return found.ticket


def keep_local_proof(
    ticket: layout.TicketDirectory, parsed: proof.Proof, images: list[Image]
) -> ProofPostReport:
    """
    A local ticket has nowhere to post: the proof is kept in its `proofs/`, as a remote one's mirror holds it.

    Its images go in a folder named after the proof, and the references follow them.
    """
    proofs_dir = ticket.dir / "proofs"
    stem = parsed["name"].removesuffix(".md")
    target = proofs_dir / parsed["name"]
    if target.exists() or (proofs_dir / stem).exists():
        raise proof_already_held(ticket, stem)
    text = proof.retarget(
        parsed["proof"], {image["reference"]: f"{stem}/{image['name']}" for image in images}
    )
    proofs_dir.mkdir(parents=True, exist_ok=True)
    if images:
        (proofs_dir / stem).mkdir()
    for image in images:
        (proofs_dir / stem / image["name"]).write_bytes(Path(image["path"]).read_bytes())
    with target.open("x", encoding="utf-8", newline="\n") as file:
        file.write(text)
    return ProofPostReport(
        ref=ticket.ref,
        ticket_dir=str(ticket.dir),
        comment={"path": str(target)},
        attached=[image["name"] for image in images],
        dropped=[],
    )


def post_proof_on_pull(
    pull: str, reference_text: str | None, directory: Path, body: str, images: list[Image]
) -> ProofPostReport:
    """A pull request with no ticket: posted to on GitHub, with nothing to mirror."""
    if reference_text:
        raise SdlcError("proof post takes a ticket reference or --pr, not both")
    match = PULL.fullmatch(pull.strip())
    if not match:
        raise SdlcError(
            f"--pr {pull}: not a pull request", hint="Write it as owner/repository#n."
        )
    fetcher = providers.load_fetcher("github")
    coordinates = {"owner": match["owner"], "repository": match["repository"]}
    posted = fetcher.post_proof(
        match["number"], coordinates, body, images, directory, pull=True
    )
    return ProofPostReport(
        ref=pull.strip(),
        comment=comment_of(posted),
        attached=posted["attached"],
        dropped=posted["dropped"],
    )


class DiagnosisPostReport(TypedDict):
    ref: str
    ticket_dir: str
    comment: dict
    plan: NotRequired[dict]
    diagnoses: NotRequired[marked.Mirrored]


def diagnosis_already_held(ticket: layout.TicketDirectory, name: str) -> SdlcError:
    return SdlcError(
        f"{ticket.ref} already holds the diagnosis {name.removesuffix('.md')}",
        hint="A diagnosis is posted once; a later run posts its own, under the time it started.",
    )


def post_diagnosis(
    reference_text: str,
    *,
    body_path: str,
    coordinate_arguments: list[str],
    context_text: str | None,
    cwd: Path,
) -> DiagnosisPostReport:
    """
    Post one diagnosis as one comment, and mirror it back into `diagnoses/`.

    The body file is never changed, so a failed post is posted again with the
    same command.
    """
    body = read_body(body_path)
    parsed = diagnosis.parse_text(body)
    if parsed is None:
        raise SdlcError(
            f"{body_path}: does not open with a diagnosis's marker line",
            hint="Its first line is `sdlc-diagnosis `{YYYY-MM-DDTHH-MM-SSZ}`` (`diagnoses.md`).",
        )
    local = local_ticket(reference_text, coordinate_arguments, context_text, cwd)
    if local is not None:
        return keep_local_diagnosis(local, parsed)
    found, coordinates = locate_remote(
        reference_text, coordinate_arguments, context_text, cwd
    )
    ticket = found.ticket
    fetcher = providers.load_fetcher(ticket.source)
    status, latest = upstream_now(found)
    held = diagnosis.diagnoses(fetcher.comments_of(latest))
    if parsed["name"] in [item["name"] for item in held]:
        raise diagnosis_already_held(ticket, parsed["name"])
    opened = open_missing_plan(fetcher, ticket, coordinates, latest)
    # A diagnosis is posted as a proof without images: both are Markdown
    # comments that may hold a `<details>` block.
    posted = fetcher.post_proof(ticket.id, coordinates, body, [], cwd)
    report = DiagnosisPostReport(
        ref=ticket.ref, ticket_dir=str(ticket.dir), comment=comment_of(posted)
    )
    if opened is not None:
        report["plan"] = opened
    if status in ONLY_SDLC_MOVED:
        fetched = fetch.fetch(reference_text, coordinate_arguments, context_text, cwd)
        report["diagnoses"] = fetched["fetched"]["diagnoses"]
    else:
        # Content that moved upstream is left for the next sync to report.
        report["diagnoses"] = fetch.mirror_diagnoses(
            reference_text, coordinate_arguments, context_text, cwd
        )
    return report


def keep_local_diagnosis(
    ticket: layout.TicketDirectory, parsed: diagnosis.Diagnosis
) -> DiagnosisPostReport:
    """A local ticket has nowhere to post: the diagnosis is kept in its `diagnoses/`, as a remote one's mirror holds it."""
    target = ticket.dir / "diagnoses" / parsed["name"]
    if target.exists():
        raise diagnosis_already_held(ticket, parsed["name"])
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf-8", newline="\n") as file:
        file.write(parsed["diagnosis"])
    return DiagnosisPostReport(
        ref=ticket.ref, ticket_dir=str(ticket.dir), comment={"path": str(target)}
    )
