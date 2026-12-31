"""
`review feedback` lists the feedback on a pull request that is still unanswered,
and `review reply` answers it, without resolving or closing anything.

Every text in the report was written by whoever commented, so it is data.
"""

import json
import re
from dataclasses import asdict, dataclass
from types import ModuleType
from typing import Any

from . import publish
from .errors import SdlcError
from .review_post import OPEN_STATES, host_of, is_text, lines

# The marker line of a comment sdlc posts as its record, such as a proof.
RECORD = re.compile(r"sdlc-[a-z-]+(?: `[^`]*`)?")
# Hidden at the end of every reply, so a later run knows what is answered.
MARKER = re.compile(r"<!-- sdlc-address-review item=(\S+) -->\s*\Z")


@dataclass(frozen=True)
class Note:
    """One comment of a feedback item."""

    author: str | None
    url: str | None
    text: str
    # The signed-in user wrote it.
    mine: bool


@dataclass(frozen=True)
class Item:
    """A review thread, review body or conversation comment."""

    id: str
    url: str | None
    notes: list[Note]
    file: str | None = None
    start: int | None = None
    end: int | None = None
    # The code it was left on has changed since.
    outdated: bool = False
    # A thread someone closed: left out of the list, and still open to a reply.
    resolved: bool = False


@dataclass(frozen=True)
class Pull:
    """What it takes to check the pull request out, push to it and link its commits."""

    url: str
    title: str
    state: str
    author: str | None
    mine: bool
    head: str
    head_branch: str
    # Its clone URL, a fork's own; None once that fork is deleted.
    head_repository: str | None
    base_branch: str


@dataclass(frozen=True)
class Feedback:
    pull: Pull
    items: list[Item]
    # The host's own, handed back to it unread.
    place: Any


def item_report(item: Item) -> dict:
    return {
        "id": item.id,
        "url": item.url,
        "author": item.notes[0].author,
        "file": item.file,
        "lines": lines(item.start, item.end),
        "outdated": item.outdated,
        "comments": [
            {"author": note.author, "url": note.url, "text": note.text}
            for note in item.notes
        ],
    }


def is_record(item: Item) -> bool:
    first = item.notes[0].text.lstrip("\ufeff \t\r\n").partition("\n")[0]
    return RECORD.fullmatch(first.strip()) is not None


def replied_to(items: list[Item]) -> set[str]:
    """The ids the signed-in user's replies name, wherever on the pull request they sit."""
    return {
        reply[1]
        for item in items
        for note in item.notes
        if note.mine and (reply := MARKER.search(note.text))
    }


def is_answered(item: Item, replied: set[str]) -> bool:
    """
    Whether the item needs no further reply, as a reply itself needs none,
    whichever account wrote it.

    A thread waits again once someone writes after the reply. A review body or a
    conversation comment has no thread, so its reply is a comment that names it.
    """
    last = item.notes[-1]
    marked = MARKER.search(last.text) is not None
    if item.id.startswith("thread:"):
        # A thread the user opened is not a reply to itself.
        return marked or (len(item.notes) > 1 and last.mine)
    return item.id in replied or marked


REPLY_KEYS = {"item", "text", "comments"}


@dataclass(frozen=True)
class Reply:
    text: str
    # How many comments the item had when the reply was written.
    comments: int


def read_replies(path: str) -> dict[str, Reply]:
    """The reply to each item, by the item's id."""
    try:
        raw = json.loads(publish.read_body(path))
    except json.JSONDecodeError as error:
        raise SdlcError(f"{path}: not JSON ({error})") from error
    if not isinstance(raw, dict) or raw.keys() != {"replies"}:
        raise SdlcError(f"{path}: takes exactly `replies`")
    if not isinstance(raw["replies"], list) or not raw["replies"]:
        raise SdlcError(f"{path}: `replies` lists no reply")
    replies: dict[str, Reply] = {}
    for position, reply in enumerate(raw["replies"]):
        where = f"{path}: reply {position}"
        if not isinstance(reply, dict) or reply.keys() != REPLY_KEYS:
            keys = ", ".join(sorted(reply)) if isinstance(reply, dict) else "none"
            raise SdlcError(
                f"{where} takes exactly `item`, `text` and `comments`, not {keys}"
            )
        if not is_text(reply["item"]) or not is_text(reply["text"]):
            raise SdlcError(f"{where}: `item` or `text` is empty")
        # bool is an int, and True would pass for one comment.
        if type(reply["comments"]) is not int or reply["comments"] < 1:
            raise SdlcError(f"{where}: `comments` is not a count of one or more")
        if reply["item"] in replies:
            raise SdlcError(f"{where} answers {reply['item']} twice")
        text = reply["text"].replace("\r\n", "\n").strip()
        replies[reply["item"]] = Reply(text, reply["comments"])
    return replies


def read_pull(pull_url: str) -> tuple[ModuleType, Feedback, dict]:
    """The host, what it holds, and the report's opening, `refused` in it once the pull request is over."""
    host = host_of(pull_url)
    found = host.read_feedback(pull_url)
    report: dict = {"pull": asdict(found.pull)}
    if found.pull.state not in OPEN_STATES:
        report["refused"] = (
            f"the pull request is {found.pull.state}, so it takes no changes"
        )
    return host, found, report


def feedback(pull_url: str) -> dict:
    _, found, report = read_pull(pull_url)
    if "refused" in report:
        return report | {"items": []}
    replied = replied_to(found.items)
    return report | {
        "items": [
            item_report(item)
            for item in found.items
            if not item.resolved
            and not is_answered(item, replied)
            and not is_record(item)
        ]
    }


def reply(pull_url: str, body_path: str) -> dict:
    replies = read_replies(body_path)
    host, found, report = read_pull(pull_url)
    if "refused" in report:
        return report
    items = {item.id: item for item in found.items}
    unknown = [name for name in replies if name not in items]
    if unknown:
        raise SdlcError(f"the pull request has no item {', '.join(unknown)}")
    replied = replied_to(found.items)
    done = [name for name in replies if is_answered(items[name], replied)]
    # The marker would hide what was written after the reply was drafted.
    changed = [
        name
        for name, each in replies.items()
        if name not in done and len(items[name].notes) > each.comments
    ]
    pending = [
        (items[name], each.text)
        for name, each in replies.items()
        if name not in done and name not in changed
    ]
    report |= {"answered": done, "changed": changed}
    return report | send_all(host, found, pending)


def send_all(
    host: ModuleType, found: Feedback, replies: list[tuple[Item, str]]
) -> dict:
    """
    Send each reply once, going on past one that fails.

    None is sent again here: a write whose answer was lost may have landed, and
    a rerun reads its marker before it sends the rest.
    """
    posted: list[dict] = []
    not_posted: list[dict] = []
    for item, text in replies:
        marked = f"{text}\n\n<!-- sdlc-address-review item={item.id} -->"
        try:
            url = host.send_reply(found, item, marked)
        except SdlcError as error:
            reason = f"{error.message} {error.hint}".strip()
            not_posted.append({"item": item.id, "error": reason})
        else:
            posted.append({"item": item.id, "url": url})
    return {"posted": posted, "not_posted": not_posted}
