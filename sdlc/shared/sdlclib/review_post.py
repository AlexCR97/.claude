"""
`review post`: preview the chosen findings of a review, or post them on a pull request.

The preview prints each request body exactly as it would be sent, and posting
sends those same bodies, so nothing goes up that was not shown.
"""

import json
import re
from dataclasses import dataclass
from types import ModuleType
from typing import Any, TypeGuard

from . import publish, sync
from .errors import SdlcError
from .review_rules import SEVERITIES

# A review of a pull request that is over notifies people who can no longer act on it there.
OPEN_STATES = ("open", "draft")


@dataclass(frozen=True)
class Finding:
    file: str
    start: int
    end: int
    severity: str
    code: str | None
    text: str
    # Post it although a comment there already raises it.
    again: bool = False
    # Never post it. It stays in the file so a comment that raises it answers for no other.
    skip: bool = False

    @property
    def comment(self) -> str:
        """The finding as the Markdown comment that raises it."""
        label = f"**{self.severity.capitalize()}**"
        if self.code:
            label += f" `{self.code}`"
        return f"{label}\n\n{self.text}"

    @property
    def section(self) -> str:
        """The finding as a section of the summary, for one that cannot sit on its lines."""
        noun = "line" if self.start == self.end else "lines"
        place = f"`{self.file}`, {noun} {lines(self.start, self.end)}"
        return f"#### {place}\n\n{self.comment}"


@dataclass(frozen=True)
class Review:
    """What the body file holds: the findings previewed, and the commit they were found at."""

    commit: str
    summary: str
    findings: list[Finding]


@dataclass(frozen=True)
class Comment:
    """A comment already on the pull request. Its text is anyone's, so it is data."""

    id: int
    url: str | None
    author: str | None
    file: str | None
    start: int | None
    end: int | None
    text: str
    # A reply speaks about the finding its thread raises, so it raises none itself.
    reply: bool = False


@dataclass(frozen=True)
class Target:
    """The pull request a review is posted on, as its host read it."""

    url: str
    title: str
    state: str
    head: str
    comments: list[Comment]
    # The host's own, handed back to it unread.
    place: Any


@dataclass(frozen=True)
class Outgoing:
    """What there is to post, each finding under its position in the body file."""

    commit: str
    summary: str
    # An earlier run already posted this summary.
    summary_there: bool
    in_summary: dict[int, Finding]
    inline: dict[int, Finding]

    @property
    def sections(self) -> list[str]:
        return [finding.section for finding in self.in_summary.values()]


@dataclass(frozen=True)
class Write:
    """One request: its JSON body, and the positions of the findings it carries."""

    findings: list[int]
    body: dict
    # Nothing after it is sent when it fails.
    required: bool = False


def lines(start: int | None, end: int | None) -> str | None:
    if start is None or start == end:
        return None if end is None else str(end)
    return f"{start}-{end}"


REVIEW_KEYS = {"commit", "summary", "findings"}
FINDING_KEYS = {"file", "line", "end_line", "severity", "code", "text", "again", "skip"}
FULL_SHA = re.compile(r"[0-9a-f]{40}")


def is_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def is_line(value: object) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def read_finding(raw: object, where: str) -> Finding:
    if not isinstance(raw, dict):
        raise SdlcError(f"{where} is not an object")
    unknown = sorted(raw.keys() - FINDING_KEYS)
    if unknown:
        raise SdlcError(f"{where} has an unknown key: {', '.join(unknown)}")
    line = raw.get("line")
    end_line = raw.get("end_line", line)
    code = raw.get("code")
    again = raw.get("again", False)
    skip = raw.get("skip", False)
    if not is_text(raw.get("file")):
        raise SdlcError(f"{where} names no `file`")
    if not is_line(line):
        raise SdlcError(f"{where}: `line` is not a line number")
    if not is_line(end_line) or end_line < line:
        raise SdlcError(f"{where}: `end_line` is not a line number from `line` on")
    if raw.get("severity") not in SEVERITIES:
        raise SdlcError(f"{where}: `severity` is not one of {', '.join(SEVERITIES)}")
    if code is not None and not is_text(code):
        raise SdlcError(f"{where}: `code` is not a rule's code")
    if not is_text(raw.get("text")):
        raise SdlcError(f"{where} has no `text`")
    if not isinstance(again, bool):
        raise SdlcError(f"{where}: `again` is not true or false")
    if not isinstance(skip, bool):
        raise SdlcError(f"{where}: `skip` is not true or false")
    if skip and again:
        raise SdlcError(f"{where} asks for both `skip` and `again`")
    return Finding(
        # Both hosts write a path with forward slashes, on Windows too.
        file=raw["file"].replace("\\", "/"),
        start=line,
        end=end_line,
        severity=raw["severity"],
        code=code,
        text=raw["text"].replace("\r\n", "\n").strip(),
        again=again,
        skip=skip,
    )


def read_review(path: str) -> Review:
    try:
        raw = json.loads(publish.read_body(path))
    except json.JSONDecodeError as error:
        raise SdlcError(f"{path}: not JSON ({error})") from error
    if not isinstance(raw, dict) or raw.keys() != REVIEW_KEYS:
        raise SdlcError(f"{path}: takes exactly {', '.join(sorted(REVIEW_KEYS))}")
    if not isinstance(raw["commit"], str) or not FULL_SHA.fullmatch(raw["commit"]):
        raise SdlcError(f"{path}: `commit` is not the full SHA of the commit reviewed")
    if not is_text(raw["summary"]):
        raise SdlcError(f"{path}: `summary` is empty")
    if not isinstance(raw["findings"], list) or not raw["findings"]:
        raise SdlcError(f"{path}: `findings` lists no finding")
    return Review(
        commit=raw["commit"],
        summary=raw["summary"].replace("\r\n", "\n").strip(),
        findings=[
            read_finding(item, f"{path}: finding {position}")
            for position, item in enumerate(raw["findings"])
        ],
    )


def host_of(url: str) -> ModuleType:
    sync.require_pull_urls([url])
    return next(host for host in sync.hosts() if host.PULL_URL.fullmatch(url.strip()))


SECTION = re.compile(
    r"^#### `(?P<file>.+)`, lines? (?P<start>\d+)(?:-(?P<end>\d+))?$", re.MULTILINE
)


@dataclass(frozen=True)
class Raising:
    """Something on the pull request that may raise a finding: a comment, or one section of a summary."""

    comment: Comment
    file: str
    start: int | None
    end: int | None
    text: str

    def is_the_comment_of(self, finding: Finding) -> bool:
        return (self.file, self.start, self.end) == (
            finding.file,
            finding.start,
            finding.end,
        ) and self.text == finding.comment.strip()

    def carries_the_code_of(self, finding: Finding) -> bool:
        return (
            self.file == finding.file
            and finding.code is not None
            and re.search(rf"(?<![\w-]){re.escape(finding.code)}(?![\w-])", self.text)
            is not None
        )

    def raises(self, finding: Finding) -> bool:
        return (
            self.carries_the_code_of(finding)
            and self.start is not None
            and self.end is not None
            and self.start <= finding.end
            and finding.start <= self.end
        )


def raisings(comments: list[Comment]) -> list[Raising]:
    found = []
    for comment in comments:
        text = comment.text.replace("\r\n", "\n")
        if comment.reply:
            continue
        if comment.file is not None:
            found.append(
                Raising(comment, comment.file, comment.start, comment.end, text.strip())
            )
            continue
        headings = list(SECTION.finditer(text))
        # Each section runs to the next one's heading, the last to the end.
        bounds = [*(heading.start() for heading in headings), len(text)]
        found += [
            Raising(
                comment,
                heading["file"],
                int(heading["start"]),
                int(heading["end"] or heading["start"]),
                text[heading.end() : end].strip(),
            )
            for heading, end in zip(headings, bounds[1:], strict=True)
        ]
    return found


def match_raised(
    findings: list[Finding], candidates: list[Raising]
) -> dict[int, Raising]:
    """
    The comment that already raises each finding, by the finding's position.

    A comment raises the finding whose code it carries on lines they share. It
    answers for one finding only, its own before any other: two findings can
    share a code and lines, and a rerun must still post the one that failed.
    """
    raised: dict[int, Raising] = {}
    free = list(candidates)
    for matches in (Raising.is_the_comment_of, Raising.raises):
        for position, finding in enumerate(findings):
            if position in raised:
                continue
            found = next((item for item in free if matches(item, finding)), None)
            if found is not None:
                raised[position] = found
                free.remove(found)
    return raised


def carries_summary(text: str, summary: str) -> bool:
    before_sections = SECTION.split(text.replace("\r\n", "\n"), maxsplit=1)[0]
    return before_sections.strip() == summary.strip()


def is_chosen(finding: Finding, raising: Raising | None) -> bool:
    if finding.skip:
        return False
    if raising is None:
        return True
    # Its own comment is there once it was posted, so a rerun does not repeat it.
    return finding.again and not raising.is_the_comment_of(finding)


def outgoing(
    host: ModuleType, target: Target, review: Review, raised: dict[int, Raising]
) -> Outgoing:
    chosen = {
        position: finding
        for position, finding in enumerate(review.findings)
        if is_chosen(finding, raised.get(position))
    }
    inline = {
        position: finding
        for position, finding in chosen.items()
        if host.lands_inline(target, finding)
    }
    return Outgoing(
        commit=review.commit,
        summary=review.summary,
        summary_there=any(
            comment.file is None and carries_summary(comment.text, review.summary)
            for comment in target.comments
        ),
        in_summary={
            position: finding
            for position, finding in chosen.items()
            if position not in inline
        },
        inline=inline,
    )


def landing(position: int, out: Outgoing) -> str:
    if position in out.inline:
        return "inline"
    return "summary" if position in out.in_summary else "nowhere"


def raised_report(raising: Raising | None) -> dict | None:
    if raising is None:
        return None
    comment = raising.comment
    return {"comment": comment.id, "url": comment.url, "author": comment.author}


def send_all(host: ModuleType, target: Target, writes: list[Write]) -> dict:
    """
    Send each write once, going on past one that fails.

    None is sent again here: a write whose answer was lost may have landed, and
    a rerun finds it on the pull request before it posts the rest.
    """
    posted: list[dict] = []
    not_posted: list[dict] = []
    for position, write in enumerate(writes):
        try:
            sent = host.send_review(target, write.body)
        except SdlcError as error:
            reason = f"{error.message} {error.hint}".strip()
            not_posted.append({"findings": write.findings, "error": reason})
            if write.required:
                not_posted += [
                    {
                        "findings": later.findings,
                        "error": "not sent: the summary failed",
                    }
                    for later in writes[position + 1 :]
                ]
                break
        else:
            posted.append({"findings": write.findings, **sent})
    return {"posted": posted, "not_posted": not_posted}


def post(pull_url: str, body_path: str, *, dry_run: bool) -> dict:
    review = read_review(body_path)
    host = host_of(pull_url)
    target = host.review_target(pull_url, review.commit)
    candidates = raisings(target.comments)
    raised = match_raised(review.findings, candidates)
    unclaimed = [item for item in candidates if item not in raised.values()]
    out = outgoing(host, target, review, raised)
    # A summary with no finding under it would say nothing the reader can act on.
    writes = host.review_writes(target, out) if out.inline or out.in_summary else []
    report = {
        "pull": {
            "url": target.url,
            "title": target.title,
            "state": target.state,
            "head": target.head,
        },
        "commit": review.commit,
        "head_moved": target.head != review.commit,
        "findings": [
            {
                "file": finding.file,
                "lines": lines(finding.start, finding.end),
                "severity": finding.severity,
                "code": finding.code,
                "lands": landing(position, out),
                "raised": raised_report(raised.get(position)),
                "same_code": [
                    item.comment.id
                    for item in unclaimed
                    if position not in raised and item.carries_the_code_of(finding)
                ],
            }
            for position, finding in enumerate(review.findings)
        ],
        "writes": [
            {"findings": write.findings, "body": write.body} for write in writes
        ],
        "comments": [
            {
                "id": comment.id,
                "url": comment.url,
                "author": comment.author,
                "file": comment.file,
                "lines": lines(comment.start, comment.end),
                "text": comment.text,
            }
            for comment in target.comments
        ],
    }
    if target.state not in OPEN_STATES:
        report["refused"] = f"the pull request is {target.state}, so nothing is posted"
    elif not dry_run:
        report |= send_all(host, target, writes)
    return report
