"""
`sync`: bring a ticket's mirror up to date and read the status of the pull
requests that deliver it, in one call every skill makes at its start.

The mirror is refreshed only when `fetch --check` finds something besides this
machine's own journal posts, so the call is cheap on an unchanged ticket.
Every pull request is read before anything is written, and a failure leaves
the mirror as it was.
"""

from dataclasses import dataclass
from functools import cache
from pathlib import Path
from types import ModuleType
from typing import TypedDict

from . import config as configuration
from . import fetch, guard, layout, providers, publish, pulls, resolve
from .errors import SdlcError

# `journal_only` is left out: it is this machine's own posts, already in `journal/`.
STALE = frozenset(
    {"journal_unmirrored", "plan_changed", "changed", "never_mirrored", "stale_mirror"}
)


class Upstream(TypedDict):
    status: str
    refreshed: bool
    fields: list[str]
    journal: list[str]


class Skipped(TypedDict):
    path: str
    branch: str
    reason: str


class Pulls(TypedDict):
    changed: bool
    lines: list[pulls.Line]
    skipped: list[Skipped]


class SyncReport(TypedDict):
    ref: str
    ticket_dir: str
    changed: bool
    upstream: Upstream
    pulls: Pulls
    plan: fetch.PlanState
    delivered: bool
    delivered_reason: str


# A pull request in one of these is still delivering work, whatever the ticket's state.
OPEN_PULL = ("open", "draft")


@cache
def hosts() -> list[ModuleType]:
    """The providers of a host that holds pull requests, such as GitHub."""
    loaded = [
        providers.load_fetcher(source)
        for source in providers.list_sources()
        if providers.is_remote(source)
    ]
    return [module for module in loaded if hasattr(module, "pulls_headed_by")]


def require_pull_urls(urls: list[str]) -> None:
    """Refuses, before anything is read, a URL that is not a pull request on a known host."""
    for url in urls:
        if not any(host.PULL_URL.fullmatch(url.strip()) for host in hosts()):
            raise SdlcError(
                f"'{url}' is not the URL of a pull request on GitHub or Azure Repos"
            )


@dataclass(frozen=True)
class Located:
    """
    The host of a worktree's pull requests, and where on it they live.

    The place is the host's own (an `owner/repository` on GitHub, a `Place` on
    Azure Repos), handed back to the same host unread.
    """

    host: ModuleType
    place: object


@dataclass(frozen=True)
class NotLocated:
    reason: str


def locate(
    directory: Path, branch: str, product: layout.Product
) -> Located | NotLocated:
    """Where the worktree's pull requests live, or why no host is asked about them."""
    if guard.git(directory, "rev-parse", "--git-dir")[0] != 0:
        return NotLocated("the directory is not in a git repository")
    if guard.protected_branches(str(directory), branch, product.ref)["protected"]:
        return NotLocated("a protected branch heads no pull request of a ticket")
    code, remote = guard.git(directory, "remote", "get-url", "origin")
    if code != 0:
        return NotLocated("it has no origin")
    for host in hosts():
        place = host.pull_host(remote)
        if place:
            return Located(host, place)
    return NotLocated("its origin is not on GitHub or Azure Repos")


def ticket_worktree(
    repository: str, branch: str, worktree_root: str | None
) -> Path | None:
    """The ticket worktree `guard.md` names for `branch` under `worktree_root`, when it exists."""
    if not worktree_root:
        return None
    candidate = Path(worktree_root) / repository / branch.replace("/", "-")
    return candidate if (candidate / ".git").exists() else None


def clone_of(repository: str, roots: list[str]) -> Path | None:
    """A git repository named `repository` that is a scan root or directly under one."""
    for root in map(Path, roots):
        candidates = [root, *(sorted(root.iterdir()) if root.is_dir() else [])]
        for candidate in candidates:
            if (
                candidate.name.casefold() == repository.casefold()
                and (candidate / ".git").exists()
            ):
                return candidate
    return None


def found_in_workspace(
    ticket: layout.TicketDirectory,
) -> tuple[list[pulls.Line], list[Skipped]]:
    """The pull requests whose head is a branch the plan's Workspace lists."""
    found: list[pulls.Line] = []
    skipped: list[Skipped] = []
    product = ticket.product
    effective = configuration.load().effective(product.namespace, product.name)
    roots = effective.get("scan_roots") or []
    worktree_root = effective.get("worktree_root")
    for row in pulls.workspace_branches(ticket.dir / "plan.md"):
        branch = row["branch"]
        listed = Path(row["path"]) if row["path"] else None
        directory = (
            listed
            if listed and listed.is_dir()
            else ticket_worktree(row["repository"], branch, worktree_root)
            or clone_of(row["repository"], roots)
        )
        if directory is None:
            skipped.append(
                {
                    "path": row["path"] or row["repository"],
                    "branch": branch,
                    "reason": f"no clone of {row['repository']} under this machine's scan roots or worktree root",
                }
            )
            continue
        located = locate(directory, branch, product)
        if isinstance(located, NotLocated):
            skipped.append(
                {"path": str(directory), "branch": branch, "reason": located.reason}
            )
            continue
        found += located.host.pulls_headed_by(located.place, branch)
    return found, skipped


# What a URL in the plan that no host recognises reports: someone wrote it there by hand.
UNKNOWN_HOST = "not on GitHub or Azure Repos"


def linked_to(found: resolve.Found, latest: dict | None) -> list[pulls.Line]:
    """The pull requests the ticket links to natively upstream, read from `latest`."""
    if latest is None:
        return []
    fetcher = providers.load_fetcher(found.ticket.source)
    return fetcher.pulls_linked(
        latest, fetch.upstream_coordinates(configuration.load(), found)
    )


def refresh_pulls(
    found: resolve.Found, latest: dict | None, named: list[str]
) -> tuple[list[str], list[pulls.Line], list[Skipped]]:
    """The URLs the plan lists, and every pull request's line, each status read anew; nothing is written."""
    ticket = found.ticket
    before = pulls.listed(ticket.dir / "plan.md")
    found_lines, skipped = found_in_workspace(ticket)
    found_lines += linked_to(found, latest)
    by_url = {line["url"]: line for line in found_lines}
    after: list[pulls.Line] = []
    for url in dict.fromkeys(before + named + list(by_url)):
        line = by_url.get(url) or next(
            (read for host in hosts() if (read := host.pull_at(url))), None
        )
        after.append(line or pulls.Line(label=url, url=url, status=UNKNOWN_HOST))
    return before, after, skipped


def refresh_mirror(
    checked: fetch.CheckReport,
    reference_text: str,
    *,
    coordinate_arguments: list[str],
    context_text: str | None,
    cwd: Path,
) -> Upstream:
    """
    Fetches the ticket anew when `checked` found it stale, naming the fields
    and journal entries that changed; an up-to-date mirror is left alone.
    """
    upstream: Upstream = {
        "status": checked["status"],
        "refreshed": False,
        "fields": [],
        "journal": [],
    }
    if checked["status"] not in STALE:
        return upstream
    mirror = Path(checked["ticket_dir"]) / "raw" / "raw.json"
    before = fetch.read_mirror(mirror) if mirror.is_file() else None
    fetched = fetch.fetch(reference_text, coordinate_arguments, context_text, cwd)
    upstream["refreshed"] = True
    upstream["journal"] = fetched["fetched"]["journal"]["written"]
    fetcher = providers.load_fetcher(fetched["source"])
    # A mirror in an older layout cannot be compared field by field; its
    # refresh is reported as a stale mirror, with no field named.
    if before is not None and fetch.in_current_layout(fetcher, before):
        old, new = fetcher.fields(before), fetcher.fields(fetch.read_mirror(mirror))
        upstream["fields"] = [
            name for name in {**new, **old} if old.get(name) != new.get(name)
        ]
    return upstream


def rebuild_plan(found: resolve.Found) -> fetch.PlanState:
    """
    Write a remote ticket's `plan.md` anew from the plan comment its mirror
    holds, without asking upstream, so a mirror written before the warning
    existed gains it, and a deleted one comes back, even offline.
    """
    ticket = found.ticket
    if ticket.source == "local":
        return "none"
    url = layout.read_json_object(ticket.dir / "ticket.json").get("url")
    if not url:
        return "none"
    fetcher = providers.load_fetcher(ticket.source)
    return fetch.mirror_plan(
        fetcher, ticket.dir, url, fetch.plan_in_mirror(fetcher, ticket.dir)
    )


def list_in_plan(
    found: resolve.Found,
    urls: list[str],
    *,
    reference_text: str,
    coordinate_arguments: list[str],
    context_text: str | None,
    cwd: Path,
) -> bool:
    """
    Add `urls` to the plan's `## Pull requests` section; whether there was a plan to add them to.

    A published plan lives upstream, so the URLs are added to the plan the
    mirror holds, published, and fetched back: a hand edit of `plan.md` never
    goes upstream with them. A plan not yet published (a local ticket's, or a
    remote one's before the migration) is edited in place.
    """
    ticket = found.ticket
    path = ticket.dir / "plan.md"
    published = (
        None
        if ticket.source == "local"
        else fetch.plan_in_mirror(providers.load_fetcher(ticket.source), ticket.dir)
    )
    if published is not None:
        coordinates = fetch.upstream_coordinates(configuration.load(), found)
        publish.write_plan(found, coordinates, pulls.with_urls(published, urls))
        fetch.fetch(reference_text, coordinate_arguments, context_text, cwd)
        return True
    if not path.is_file():
        return False
    text = pulls.with_urls(path.read_text(encoding="utf-8"), urls)
    layout.replace_file(path, text.encode("utf-8"))
    return True


class Unjudged(SdlcError):
    """The ticket's state, or a pull request's, could not be read, so no verdict holds."""


def judge(found: resolve.Found, raw: dict, lines: list[pulls.Line]) -> tuple[bool, str]:
    """
    Whether the ticket's work is delivered, judged from `raw`, the ticket as
    upstream holds it: final upstream, with no pull request that delivers it
    still open or unreadable.
    """
    ticket = found.ticket
    fetcher = providers.load_fetcher(ticket.source)
    try:
        final, state = fetcher.terminal(
            raw, fetch.upstream_coordinates(configuration.load(), found)
        )
    except SdlcError as error:
        raise Unjudged(
            f"the state of {ticket.ref} could not be judged: {error.message}"
        ) from error
    if not final:
        return False, f"{ticket.ref} is {state} upstream"
    for line in lines:
        status = line["status"].split(",")[0]
        if status in OPEN_PULL:
            return False, f"{line['label']} is still {status}"
    for line in lines:
        if line["status"] == UNKNOWN_HOST:
            raise Unjudged(f"{line['url']} is {UNKNOWN_HOST}, so its state is unknown")
    return True, f"{ticket.ref} is {state} upstream and no pull request is open"


def delivered(found: resolve.Found, lines: list[pulls.Line]) -> tuple[bool, str]:
    """The verdict of `judge` on the ticket's mirror, which a sync has just made current."""
    ticket = found.ticket
    if not providers.is_remote(ticket.source):
        return False, f"{ticket.ref} is a {ticket.source} ticket, with no upstream"
    mirror = ticket.dir / "raw" / "raw.json"
    if not mirror.is_file():
        return False, f"{ticket.ref} has no mirror to read its state from"
    try:
        return judge(found, fetch.read_mirror(mirror), lines)
    except Unjudged as error:
        # The verdict only advises; a sync that read everything else still succeeds.
        return False, error.message


def sync(
    reference_text: str,
    *,
    pull_urls: list[str],
    coordinate_arguments: list[str],
    context_text: str | None,
    cwd: Path,
) -> SyncReport:
    """
    Refreshes the ticket's mirror and reads its pull requests' statuses,
    `pull_urls` among them; see the module docstring for what a failure keeps.
    """
    require_pull_urls(pull_urls)
    config = configuration.load()
    found = resolve.locate_existing(
        config,
        resolve.parse_reference(reference_text),
        coordinate_arguments,
        layout.parse_context(context_text),
        cwd,
    )
    try:
        # Before upstream is asked, so the rebuild also happens offline.
        plan_state = rebuild_plan(found)
        checked, latest = fetch.assess(config, found)
        before, after, skipped = refresh_pulls(found, latest, pull_urls)
        upstream = refresh_mirror(
            checked,
            reference_text,
            coordinate_arguments=coordinate_arguments,
            context_text=context_text,
            cwd=cwd,
        )
        if upstream["refreshed"]:
            plan_state = rebuild_plan(found)
    except (OSError, UnicodeError) as error:
        # A mirror write that fails partway must report like any other failed sync.
        raise SdlcError(f"could not write the mirror: {error}") from error
    added = [line["url"] for line in after if line["url"] not in before]
    pulls_changed = False
    if added:
        pulls_changed = list_in_plan(
            found,
            added,
            reference_text=reference_text,
            coordinate_arguments=coordinate_arguments,
            context_text=context_text,
            cwd=cwd,
        )
    verdict, reason = delivered(found, after)
    return {
        "ref": checked["ref"],
        "ticket_dir": checked["ticket_dir"],
        "changed": upstream["refreshed"] or pulls_changed,
        "upstream": upstream,
        "pulls": {"changed": pulls_changed, "lines": after, "skipped": skipped},
        "plan": plan_state,
        "delivered": verdict,
        "delivered_reason": reason,
    }
