"""
`fetch`: mirror a ticket from its source into the ticket's `raw/` directory,
and its journal entries upstream into `journal/`.

The ticket is found, or filed, by the same logic `resolve` uses, so a ticket's
own coordinates win over any binding and a first fetch lands under the bound
product. The source's fetcher writes `raw/` and returns the fields the source
determines; this module records them in `ticket.json` and leaves every other
key alone, which is how a `type` the model recorded survives a refresh.

Nothing is written when the source cannot be read: a half-mirrored ticket
would read as a complete one.
"""

import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, NotRequired, TypedDict

from . import config as configuration
from . import diagnosis, filing, journal, layout, marked, proof, providers, resolve
from . import plan as plans
from .config import Config, describe
from .errors import EXIT_AMBIGUOUS, SdlcError
from .layout import Scope

FETCHED_FIELDS = ("title", "state", "url", "fingerprint")


class FetchReport(resolve.ResolveReport):
    fetched: dict


CheckStatus = Literal[
    "unchanged",
    "journal_only",
    "journal_unmirrored",
    "plan_changed",
    "changed",
    "never_mirrored",
    "stale_mirror",
    "local",
]


class CheckReport(TypedDict):
    ref: str
    ticket_dir: str
    changed: bool
    status: CheckStatus
    recorded: dict | None
    live: dict | None
    reason: NotRequired[str]
    coordinates: NotRequired[dict[str, str]]
    last_fetched_at: NotRequired[str | None]
    journal: NotRequired[journal.Comparison]
    proofs: NotRequired[marked.Compared]
    diagnoses: NotRequired[marked.Compared]


def in_current_layout(fetcher, mirror: dict) -> bool:
    """Whether `mirror` has every top-level key the source's provider reads."""
    return all(key in mirror for key in fetcher.MIRROR_KEYS)


def read_mirror(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as error:
        raise SdlcError(
            f"{path}: is not a readable mirror ({error})",
            hint="Refresh it with `/sdlc:intake`.",
        ) from error


def bound_namespace_value(
    config: Config, source: str, name: str, context: Scope | None
) -> str:
    """The one value of a namespace-level coordinate to read upstream with, from the bindings."""
    searched = [[context.namespace] if context else [], sorted(config.namespaces)]
    for namespaces in searched:
        values: dict[str, str] = {}
        for namespace in namespaces:
            value = config.namespace_binding(source, namespace).get(name)
            if value:
                values.setdefault(value.casefold(), value)
        if len(values) == 1:
            return next(iter(values.values()))
        if len(values) > 1:
            raise SdlcError(
                f"more than one {source} {name} is bound: {', '.join(sorted(values.values()))}",
                EXIT_AMBIGUOUS,
                f"Pass --context namespace, or --coordinate {name}=...",
            )
    raise SdlcError(
        f"no {source} {name} is bound, so there is nowhere to read the ticket from",
        hint=f"Run `/sdlc:setup` to bind {source}, or pass --coordinate {name}=...",
    )


def require_bound_product(config: Config, source: str, found: dict[str, str]) -> None:
    """
    A ticket's own coordinates must name a product, never fall back to a default one.

    Nothing moves a ticket after it is filed, so a work item filed under
    `default` because its project was unbound could only be fixed by hand.
    """
    if not any(
        not product.is_fallback
        and filing.binds_all(config.binding(source, product), found)
        for product in layout.products()
    ):
        raise SdlcError(
            f"no product is bound to {source} {describe(found)}",
            hint="Run `/sdlc:setup` to bind them, naming the namespace and product.",
        )


def discoverer(
    config: Config, context: Scope | None
) -> Callable[[str, str, dict[str, str]], dict[str, str]]:
    """
    Lets a source that cannot tell a ticket's product from its id ask upstream first.

    An Azure DevOps id names no project, so reading it from the work item is
    what files it, the first time, under the product bound to that project.
    """

    def discover(source: str, ticket_id: str, given: dict[str, str]) -> dict[str, str]:
        find = getattr(providers.load_fetcher(source), "discover_coordinates", None)
        declared = providers.coordinates(source)
        if find is None or all(name in given for name in declared):
            return {}
        known = dict(given)
        for name, level in declared.items():
            if level == "namespace" and name not in known:
                known[name] = bound_namespace_value(config, source, name, context)
        found = find(ticket_id, known)
        require_bound_product(config, source, found)
        return found

    return discover


def upstream_coordinates(config: Config, found: resolve.Found) -> dict[str, str]:
    ticket = found.ticket
    if not providers.is_remote(ticket.source):
        raise SdlcError(
            f"{ticket.ref} is a {ticket.source} ticket, which has no upstream to fetch from"
        )

    coordinates = {**resolve.ticket_coordinates(config, ticket), **found.coordinates}
    missing = [
        name for name in providers.coordinates(ticket.source) if name not in coordinates
    ]
    if missing:
        raise SdlcError(
            f"{ticket.product.ref} has no {ticket.source} {', '.join(missing)} to fetch from",
            hint="Bind them with `/sdlc:setup`, or name them with --coordinate.",
        )
    return coordinates


def fetch(
    reference_text: str,
    coordinate_arguments: list[str],
    context_text: str | None,
    cwd: Path,
) -> FetchReport:
    config = configuration.load()
    context = layout.parse_context(context_text)
    found = resolve.locate_existing(
        config,
        resolve.parse_reference(reference_text),
        coordinate_arguments,
        context,
        cwd,
        discoverer(config, context),
    )
    ticket = found.ticket

    coordinates = upstream_coordinates(config, found)

    fetcher = providers.load_fetcher(ticket.source)
    before = plan_in_mirror(fetcher, ticket.dir)
    mirrored = fetcher.fetch(ticket.id, coordinates, ticket.dir / "raw")

    mirrored_journal = journal.mirror(mirrored["comments"], ticket.dir / "journal")
    mirrored_proofs = proof.mirror(mirrored["comments"], ticket.dir / "proofs")
    mirrored_diagnoses = diagnosis.mirror(
        mirrored["comments"], ticket.dir / "diagnoses"
    )
    plan_state = mirror_plan(fetcher, ticket.dir, mirrored["url"], before)

    record_path = ticket.dir / "ticket.json"
    record = layout.read_json_object(record_path)
    record.update(source=ticket.source, id=ticket.id, coordinates=coordinates)
    record.update({field: mirrored[field] for field in FETCHED_FIELDS})
    record["last_fetched_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    layout.replace_file(record_path, layout.json_bytes(record))

    return FetchReport(
        **resolve.report(
            config,
            ticket,
            exists=found.exists,
            context=context,
            chosen=found.chosen,
        ),
        fetched={
            **mirrored["report"],
            "journal": mirrored_journal,
            "proofs": mirrored_proofs,
            "diagnoses": mirrored_diagnoses,
            "plan": plan_state,
        },
    )


def plan_text(fetcher, raw: dict) -> str | None:
    return plans.text_of(
        [comment["text"] for comment in fetcher.comments_of(raw)],
        fetcher.comment_ids(raw),
    )


PlanState = Literal["mirrored", "edited_locally", "none"]


def plan_in_mirror(fetcher, ticket_dir: Path) -> str | None:
    """The plan comment's body as the mirror holds it now, or None when it holds none or cannot be read."""
    mirror = ticket_dir / "raw" / "raw.json"
    if not mirror.is_file():
        return None
    try:
        raw = read_mirror(mirror)
    except SdlcError:
        return None
    if not in_current_layout(fetcher, raw):
        return None
    text = plan_text(fetcher, raw)
    return None if text is None else plans.body_of(text)


def mirror_plan(fetcher, ticket_dir: Path, url: str, before: str | None) -> PlanState:
    """
    Write `plan.md` from the ticket's plan comment, as the mirror holds it.

    A remote ticket's plan lives upstream, so this is the only writer of its
    `plan.md`. With no plan comment, a local `plan.md` is left alone: it is a
    plan not yet published, and the one-off migration publishes it. Once there
    is one, `plan.md` is its mirror, and a mirror edited by hand, unlike both
    the plan `before` (the mirror's before this fetch) and the one it holds
    now, is kept: overwriting it would lose an edit that never reached the
    plan comment. With no plan `before`, `plan.md` was a plan not yet
    published, which the new plan comment supersedes.
    """
    now = plan_in_mirror(fetcher, ticket_dir)
    if now is None:
        return "none"
    path = ticket_dir / "plan.md"
    if (
        before is not None
        and path.is_file()
        and plans.is_hand_edited(path.read_text(encoding="utf-8"), [before, now])
    ):
        return "edited_locally"
    layout.replace_file(path, plans.warned(url, now).encode("utf-8"))
    return "mirrored"


class JournalReport(TypedDict):
    ref: str
    ticket_dir: str
    journal: journal.Mirrored


def mirror_journal(
    reference_text: str,
    coordinate_arguments: list[str],
    context_text: str | None,
    cwd: Path,
) -> JournalReport:
    """
    Mirror only the journal entries upstream, leaving `raw/` and `ticket.json` alone.

    `checkpoint` runs this after posting, so the entry reaches `journal/` as
    upstream holds it, without the refresh a full fetch would be.
    """
    ticket, comments = comments_upstream(
        reference_text, coordinate_arguments, context_text, cwd
    )
    return JournalReport(
        ref=ticket.ref,
        ticket_dir=str(ticket.dir),
        journal=journal.mirror(comments, ticket.dir / "journal"),
    )


def mirror_proofs(
    reference_text: str,
    coordinate_arguments: list[str],
    context_text: str | None,
    cwd: Path,
) -> proof.Mirrored:
    """Mirror only the proof comments upstream, as `mirror_journal` does the journal, after `proof post`."""
    ticket, comments = comments_upstream(
        reference_text, coordinate_arguments, context_text, cwd
    )
    return proof.mirror(comments, ticket.dir / "proofs")


def mirror_diagnoses(
    reference_text: str,
    coordinate_arguments: list[str],
    context_text: str | None,
    cwd: Path,
) -> marked.Mirrored:
    """Mirror only the diagnosis comments upstream, as `mirror_proofs` does the proofs, after `diagnosis post`."""
    ticket, comments = comments_upstream(
        reference_text, coordinate_arguments, context_text, cwd
    )
    return diagnosis.mirror(comments, ticket.dir / "diagnoses")


def comments_upstream(
    reference_text: str,
    coordinate_arguments: list[str],
    context_text: str | None,
    cwd: Path,
) -> tuple[layout.TicketDirectory, list[journal.Comment]]:
    """The ticket and its comments as upstream holds them now, read against its mirror."""
    config = configuration.load()
    context = layout.parse_context(context_text)
    found = resolve.locate_existing(
        config,
        resolve.parse_reference(reference_text),
        coordinate_arguments,
        context,
        cwd,
    )
    ticket = found.ticket
    coordinates = upstream_coordinates(config, found)
    raw_json = ticket.dir / "raw" / "raw.json"
    if not raw_json.is_file():
        raise SdlcError(
            f"{ticket.ref} has no mirror to read its journal against",
            hint=f"Mirror it first with `sync {ticket.ref}`.",
        )
    mirror = read_mirror(raw_json)
    fetcher = providers.load_fetcher(ticket.source)
    answer = fetcher.check(ticket.id, coordinates, mirror)
    return ticket, fetcher.comments_of(answer.get("upstream") or mirror)


def check(
    reference_text: str,
    coordinate_arguments: list[str],
    context_text: str | None,
    cwd: Path,
) -> CheckReport:
    """
    Whether the ticket changed upstream since it was mirrored, writing nothing.

    `status` is the one answer a skill acts on; the values are defined in
    `journal.md`. `changed` is true for a ticket never mirrored too: with no
    recorded revision there is nothing to vouch that the mirror matches
    upstream, which is the safe answer for a caller about to write upstream.
    `stale_mirror` is a recorded revision with no `raw/raw.json`, or one in
    an older layout than the provider reads; it is answered without asking
    upstream.
    """
    config = configuration.load()
    context = layout.parse_context(context_text)
    found = resolve.locate_existing(
        config,
        resolve.parse_reference(reference_text),
        coordinate_arguments,
        context,
        cwd,
    )
    return assess(config, found)[0]


def assess(config: Config, found: resolve.Found) -> tuple[CheckReport, dict | None]:
    """
    The revision check of `check`, with the ticket as upstream holds it now.

    The second value is the live read when the revision moved, the mirror when
    it did not, and None when there is no mirror to compare: what a writer
    reads the ticket's comments from without asking upstream twice.
    """
    ticket = found.ticket
    report: CheckReport = {
        "ref": ticket.ref,
        "ticket_dir": str(ticket.dir),
        "recorded": None,
        "live": None,
        "changed": False,
        "status": "local",
    }

    if not providers.is_remote(ticket.source):
        report["reason"] = (
            f"a {ticket.source} ticket has no upstream, so nothing can change under it"
        )
        return report, None

    record = layout.read_json_object(ticket.dir / "ticket.json") if found.exists else {}
    recorded = record.get("fingerprint")
    if not recorded:
        report.update(changed=True, status="never_mirrored")
        report["reason"] = (
            f"{ticket.ref} has never been fetched, so there is no recorded revision to compare"
        )
        return report, None

    if not (ticket.dir / "raw" / "raw.json").is_file():
        # A mirror from before the current shape holds a revision that still
        # matches upstream, yet `resume` and `submit` read `raw/raw.json`.
        report.update(changed=True, status="stale_mirror", recorded=recorded)
        report["reason"] = (
            f"the mirror of {ticket.ref} is in an older shape that lacks raw/raw.json; "
            f"refresh it with `/sdlc:intake {ticket.ref}`"
        )
        return report, None

    mirror = read_mirror(ticket.dir / "raw" / "raw.json")
    fetcher = providers.load_fetcher(ticket.source)
    if not in_current_layout(fetcher, mirror):
        report.update(changed=True, status="stale_mirror", recorded=recorded)
        report["reason"] = (
            f"the mirror of {ticket.ref} is in an older layout than this sdlc reads; "
            f"refresh it with `/sdlc:intake {ticket.ref}`"
        )
        return report, None
    coordinates = upstream_coordinates(config, found)
    answer = fetcher.check(ticket.id, coordinates, mirror)
    live = answer["fingerprint"]
    upstream = answer.get("upstream")
    changed = live != recorded
    comments = fetcher.comments_of(upstream or mirror)
    entries = journal.compare(comments, ticket.dir / "journal")
    proofs = proof.compare(comments, ticket.dir / "proofs")
    diagnoses = diagnosis.compare(comments, ticket.dir / "diagnoses")
    # Every checkpoint and plan edit posts a comment, which moves the revision;
    # telling those apart keeps `resume` and `submit` from calling for a
    # refresh of the ticket's content after each one.
    only_sdlc = not changed or (
        upstream is not None
        and fetcher.signature(upstream) == fetcher.signature(mirror)
    )
    status: CheckStatus
    if not only_sdlc:
        status = "changed"
    elif upstream is not None and plan_text(fetcher, upstream) != plan_text(
        fetcher, mirror
    ):
        status = "plan_changed"
    elif entries["unmirrored"] or proofs["unmirrored"] or diagnoses["unmirrored"]:
        # A proof or a diagnosis another machine posted is mirrored by the same refresh as an entry.
        status = "journal_unmirrored"
    else:
        status = "journal_only" if changed else "unchanged"
    report.update(changed=changed, status=status, recorded=recorded, live=live)
    report["coordinates"] = coordinates
    report["last_fetched_at"] = record.get("last_fetched_at")
    report["journal"] = entries
    report["proofs"] = proofs
    report["diagnoses"] = diagnoses
    return report, upstream or mirror
