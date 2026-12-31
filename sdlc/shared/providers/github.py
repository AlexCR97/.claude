"""
Mirror a GitHub issue through the `gh` CLI, which holds the credentials: no
token is read, printed or stored here.
"""

import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any, TypedDict
from urllib.parse import unquote, urlparse

from sdlclib import journal, layout, plan, process, proof
from sdlclib.errors import EXIT_NOT_FOUND, SdlcError
from sdlclib.pulls import Line
from sdlclib.review_feedback import Feedback, Item, Note, Pull
from sdlclib.review_post import Comment, Finding, Outgoing, Target, Write

GH_HINT = "Install the GitHub CLI and run `gh auth login`, then try again."

# The top-level keys of `raw/raw.json` this provider reads; a mirror lacking one is in an older layout.
MIRROR_KEYS = (
    "issue",
    "comments",
    "parent",
    "sub_issues",
    "blocked_by",
    "blocking",
    "attachments",
)
# GitHub refuses a longer issue comment; it counts characters, not bytes (verified 2026-12-16).
MAX_COMMENT_LENGTH = 65536


def gh(args: list[str]) -> subprocess.CompletedProcess:
    executable = process.find("gh")
    if not executable:
        raise SdlcError("the GitHub CLI ('gh') was not found on PATH", hint=GH_HINT)
    return process.run([executable, *args])


NOT_FOUND = "404"
SIGNED_OUT_MARKERS = ("HTTP 401", "gh auth login")


def failure_of(result: subprocess.CompletedProcess) -> str:
    return (result.stderr or result.stdout).decode("utf-8", "replace").strip()


def require_auth() -> None:
    result = gh(["auth", "status"])
    if result.returncode != 0:
        raise SdlcError(f"not signed in to GitHub: {failure_of(result)}", hint=GH_HINT)


def gh_json(args: list[str]) -> Any:
    """
    The decoded JSON a `gh` call prints, named in an error by its first two arguments.

    A 404 raises with `EXIT_NOT_FOUND`, and a rejected sign-in with the hint to sign in.
    """
    result = gh(args)
    # A 404 or a rejected sign-in is an answer, and asking again gets the same one.
    answered = (NOT_FOUND, *SIGNED_OUT_MARKERS)
    if result.returncode != 0 and not any(m in failure_of(result) for m in answered):
        # GitHub drops connections now and then; one more try is cheaper than a failed call.
        result = gh(args)
    if result.returncode != 0:
        detail = failure_of(result)
        signed_out = any(marker in detail for marker in SIGNED_OUT_MARKERS)
        raise SdlcError(
            f"`gh {' '.join(args[:2])}` failed: {detail}",
            EXIT_NOT_FOUND if NOT_FOUND in detail else 1,
            hint=GH_HINT if signed_out else "",
        )
    return json.loads(result.stdout)


def api(path: str, paginate: bool = False) -> Any:
    """The decoded JSON of a `gh api` call: an object, or with `paginate` the list of every page's items."""
    args = ["api", path, "-H", "Accept: application/vnd.github+json"]
    if paginate:
        args += ["--paginate", "--slurp"]
    payload = gh_json(args)
    if paginate:
        return [item for page in payload for item in page]
    return payload


def send(path: str, method: str, payload: dict) -> Any:
    """
    The decoded JSON of a `gh api` call that writes, sending `payload` as its body.

    Never retried: a write whose answer was lost may have landed, and sending
    it again would post a comment twice.
    """
    with tempfile.TemporaryDirectory() as scratch:
        body = Path(scratch) / "body.json"
        body.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        result = gh(
            [
                "api",
                path,
                "-X",
                method,
                "-H",
                "Accept: application/vnd.github+json",
                "--input",
                str(body),
            ]
        )
    if result.returncode != 0:
        detail = failure_of(result)
        signed_out = any(marker in detail for marker in SIGNED_OUT_MARKERS)
        raise SdlcError(
            f"`gh api -X {method} {path}` failed: {detail}",
            hint=GH_HINT if signed_out else "",
        )
    return json.loads(result.stdout)


def repository_of(coordinates: dict) -> str:
    return f"{coordinates['owner']}/{coordinates['repository']}"


def post_comment(ticket_id: str, coordinates: dict, text: str) -> dict:
    posted = send(
        f"repos/{repository_of(coordinates)}/issues/{ticket_id}/comments",
        "POST",
        {"body": text},
    )
    return {"id": posted["id"], "node_id": posted.get("node_id")}


def edit_comment(ticket_id: str, coordinates: dict, comment_id: int, text: str) -> None:
    send(
        f"repos/{repository_of(coordinates)}/issues/comments/{comment_id}",
        "PATCH",
        {"body": text},
    )


COMMENT_URL = re.compile(r"#issuecomment-(\d+)\s*$")


def post_proof(
    ticket_id: str,
    coordinates: dict,
    body: str,
    images: list[dict],
    proof_dir: Path,
    pull: bool = False,
) -> dict:
    """
    Post a proof as one comment, each image attached with `gh … comment --attach`.

    `gh` resolves a reference such as `./claim-1.png` against the working
    directory and rewrites it to the uploaded file's URL, so it runs in the
    proof directory. Never retried: a write whose answer was lost may have landed.
    """
    comments = f"repos/{repository_of(coordinates)}/issues/{ticket_id}/comments"
    if not images:
        sent = send(comments, "POST", {"body": body})
        return {"id": sent["id"], "url": sent.get("html_url"), "attached": [], "dropped": []}
    unsupported = attach_unsupported()
    if unsupported:
        return post_text_only(comments, body, images, unsupported)
    with tempfile.TemporaryDirectory() as scratch:
        body_file = Path(scratch) / "comment.md"
        body_file.write_text(body, encoding="utf-8")
        attachments: list[str] = []
        for image in images:
            attachments += ["--attach", f"{image['reference']}#{image['alt'] or image['name']}"]
        executable = process.find("gh")
        if not executable:
            raise SdlcError("the GitHub CLI ('gh') was not found on PATH", hint=GH_HINT)
        command = [
            executable,
            "pr" if pull else "issue",
            "comment",
            str(ticket_id),
            "--repo",
            repository_of(coordinates),
            "--body-file",
            str(body_file),
            *attachments,
        ]
        result = process.run(command, cwd=proof_dir)
    if result.returncode != 0:
        detail = failure_of(result)
        if "upload" in detail.lower():
            # gh uploads every attachment before it posts the comment, so a
            # refused upload posted nothing, and the text alone can go up.
            return post_text_only(comments, body, images, f"gh could not upload them ({detail})")
        raise SdlcError(
            f"`gh {command[1]} comment` failed: {detail}",
            hint="The proof directory is kept as it was: run the same `proof post` again once the cause is fixed.",
        )
    printed = result.stdout.decode("utf-8", "replace").strip()
    found = COMMENT_URL.search(printed)
    if not found:
        raise SdlcError(
            f"`gh {command[1]} comment` posted, but printed no comment URL: {printed}",
            hint="Read the ticket again before posting: the proof may be upstream already.",
        )
    return {
        "id": int(found.group(1)),
        "url": printed.splitlines()[-1].strip(),
        "attached": [image["name"] for image in images],
        "dropped": [],
    }


# `gh issue comment --attach` and `gh pr comment --attach` arrived in gh 2.99.
ATTACH_SINCE = (2, 99)
GH_VERSION = re.compile(r"gh version (\d+)\.(\d+)\.(\d+)")


def attach_unsupported() -> str:
    """Why this `gh` cannot attach images, or an empty string when it can."""
    found = GH_VERSION.search(gh(["--version"]).stdout.decode("utf-8", "replace"))
    if not found:
        return ""
    if (int(found.group(1)), int(found.group(2))) >= ATTACH_SINCE:
        return ""
    return f"gh {'.'.join(found.groups())} cannot attach them; gh 2.99 or later can"


def post_text_only(comments: str, body: str, images: list[dict], reason: str) -> dict:
    posted = send(comments, "POST", {"body": proof.text_only(body, images, reason)})
    return {
        "id": posted["id"],
        "url": posted.get("html_url"),
        "attached": [],
        "dropped": [{"name": image["name"], "reason": reason} for image in images],
    }


PIN = "mutation($id:ID!){pinIssueComment(input:{issueCommentId:$id}){issueComment{isPinned}}}"


def pin_comment(posted: dict) -> None:
    """Pin the plan to the top of the issue; GitHub pins one comment per issue, by its node id."""
    gh_json(["api", "graphql", "-f", f"query={PIN}", "-f", f"id={posted['node_id']}"])


def comment_ids(raw: dict) -> list[int]:
    return [comment["id"] for comment in raw["comments"]]


URL = re.compile(r"https://[^\s)\]>\"'<]+")
MARKDOWN_LINK = re.compile(r"!?\[([^\]]*)\]\((https://[^)\s]+)")
ASSET = re.compile(r"/user-attachments/assets/([0-9a-f-]{36})")

# Enough to give a download an extension a viewer recognises: an `assets` URL
# carries no file name.
SIGNATURES = (
    (b"\x89PNG", ".png"),
    (b"\xff\xd8\xff", ".jpg"),
    (b"GIF8", ".gif"),
    (b"%PDF", ".pdf"),
    (b"PK\x03\x04", ".zip"),
)


def is_attachment(url: str) -> bool:
    parsed = urlparse(url)
    # `gh api` signs a request for the host it is given, so the host must be one
    # of GitHub's own, compared exactly and with no userinfo or port.
    if parsed.scheme != "https" or parsed.netloc != parsed.hostname:
        return False
    if parsed.hostname == "github.com":
        return parsed.path.startswith("/user-attachments/") or bool(
            re.match(r"/[^/]+/[^/]+/files/\d+/", parsed.path)
        )
    return parsed.hostname == "user-images.githubusercontent.com"


def find_attachments(texts: list[tuple[str, str | None]]) -> list[dict]:
    """Every attachment URL in the body and comments, once, with the name its author gave it."""
    found: dict[str, dict] = {}
    for where, text in texts:
        text = text or ""
        names = {url: name for name, url in MARKDOWN_LINK.findall(text)}
        for url in (match.rstrip(".,;:") for match in URL.findall(text)):
            if url in found or not is_attachment(url):
                continue
            name = names.get(url) or unquote(urlparse(url).path.rsplit("/", 1)[-1])
            found[url] = {"url": url, "name": name, "found_in": where}
    return list(found.values())


def local_stem(url: str) -> str:
    """Deterministic, so a refresh recognises what it already downloaded."""
    asset = ASSET.search(urlparse(url).path)
    if asset:
        return asset.group(1)
    tail = unquote(urlparse(url).path).rstrip("/").split("/")[-2:]
    return re.sub(r"[^A-Za-z0-9._-]", "_", "-".join(tail))


def downloaded_file(raw_dir: Path, stem: str) -> Path | None:
    return next(
        (path for path in sorted(raw_dir.glob(f"{stem}*")) if path.is_file()), None
    )


def extension_of(content: bytes) -> str:
    return next((ext for magic, ext in SIGNATURES if content.startswith(magic)), "")


def download(attachment: dict, raw_dir: Path) -> str:
    """Returns "kept", "downloaded" or "failed", recording the file name or the error on the attachment."""
    stem = local_stem(attachment["url"])
    existing = downloaded_file(raw_dir, stem)
    if existing:
        attachment["local_filename"] = existing.name
        return "kept"

    try:
        result = gh(["api", attachment["url"]])
    except SdlcError as error:
        attachment.update(local_filename=None, error=str(error))
        return "failed"
    if result.returncode != 0 or not result.stdout:
        detail = result.stderr.decode("utf-8", "replace").strip() or "empty response"
        attachment.update(local_filename=None, error=detail)
        return "failed"

    name = stem if "." in stem else stem + extension_of(result.stdout)
    (raw_dir / name).write_bytes(result.stdout)
    attachment["local_filename"] = name
    return "downloaded"


def parent_of(base: str) -> dict | None:
    """An issue without a parent answers 404, which is an answer, not a failure."""
    try:
        return api(f"{base}/parent")
    except SdlcError as error:
        if error.code == EXIT_NOT_FOUND:
            return None
        raise


def content(raw: dict, comments: list[dict]) -> dict:
    """What a reader would notice change. `updated_at` is left out on purpose: it moves for activity that changes nothing the mirror holds."""

    def state_of(issues: list[dict]) -> list[tuple]:
        return [(issue["number"], issue["state"]) for issue in issues]

    issue = raw["issue"]
    return {
        "title": issue["title"],
        "body": issue["body"],
        "state": issue["state"],
        "labels": sorted(label["name"] for label in issue["labels"]),
        "comments": [(comment["id"], comment["body"]) for comment in comments],
        "parent": raw["parent"]["number"] if raw["parent"] else None,
        "sub_issues": state_of(raw["sub_issues"]),
        "blocked_by": state_of(raw["blocked_by"]),
        "blocking": state_of(raw["blocking"]),
    }


def fingerprint(raw: dict) -> dict:
    """GitHub has no revision, so the revision is a hash of the issue's content."""
    canonical = json.dumps(
        content(raw, raw["comments"]), sort_keys=True, ensure_ascii=False
    )
    return {"sha256": hashlib.sha256(canonical.encode("utf-8")).hexdigest()}


def signature(raw: dict) -> dict:
    """The issue's content without its journal entries and plan, so sdlc's own comments do not read as a change."""
    return content(raw, plan.without_sdlc(raw["comments"], comments_of(raw)))


HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")


def split_criteria(body: str) -> tuple[str, str]:
    """
    The body as (description, acceptance criteria).

    GitHub has no criteria field: they are the `Acceptance Criteria` section,
    ending at the next heading of the same or a higher level.
    """
    lines = body.replace("\r\n", "\n").split("\n")
    start: int | None = None
    level = 0
    for index, line in enumerate(lines):
        heading = HEADING.match(line)
        if not heading:
            continue
        depth = len(heading.group(1))
        if start is None and heading.group(2).casefold() == "acceptance criteria":
            start, level = index, depth
        elif start is not None and depth <= level:
            return (
                "\n".join(lines[:start] + lines[index:]),
                "\n".join(lines[start:index]),
            )
    if start is None:
        return body, ""
    return "\n".join(lines[:start]), "\n".join(lines[start:])


def fields(raw: dict) -> dict:
    """The issue's content by the field `sync` names when it changes; journal entries are left out."""
    rest = signature(raw)
    description, criteria = split_criteria(rest.pop("body") or "")
    return {
        "title": rest.pop("title"),
        "state": rest.pop("state"),
        "description": description,
        "acceptance_criteria": criteria,
        **rest,
    }


def read_issue(ticket_id: str, coordinates: dict) -> dict:
    """
    Everything the mirror holds that comes from the issue's own endpoints, written nowhere.

    `fetch` and `check` both read through here, so the fingerprint is computed
    from one shape of data and cannot drift between the two.
    """
    repository = f"{coordinates['owner']}/{coordinates['repository']}"
    base = f"repos/{repository}/issues/{ticket_id}"

    require_auth()
    issue = api(base)
    if "pull_request" in issue:
        raise SdlcError(
            f"{repository}#{ticket_id} is a pull request, not an issue",
            hint="A pull request is not a ticket; fetch the issue it closes instead.",
        )
    return {
        "meta": {"repository": repository, "issue_number": int(ticket_id)},
        "issue": issue,
        "comments": api(f"{base}/comments", paginate=True),
        "parent": parent_of(base),
        "sub_issues": api(f"{base}/sub_issues", paginate=True),
        "blocked_by": api(f"{base}/dependencies/blocked_by", paginate=True),
        "blocking": api(f"{base}/dependencies/blocking", paginate=True),
    }


def comments_of(raw: dict) -> list[journal.Comment]:
    return [
        journal.Comment(
            text=comment["body"], author=(comment.get("user") or {}).get("login")
        )
        for comment in raw["comments"]
    ]


def terminal(raw: dict, coordinates: dict) -> tuple[bool, str]:
    """Whether the issue is in a final state, and that state; a closed issue is, whatever the reason."""
    state = raw["issue"]["state"]
    return state == "closed", state


def gone(ticket_id: str, coordinates: dict) -> bool:
    """
    Whether the issue itself no longer exists. GitHub answers 404 too for a
    repository the signed-in account cannot see, so the repository reads first.
    """
    repository = f"{coordinates['owner']}/{coordinates['repository']}"
    try:
        api(f"repos/{repository}")
    except SdlcError as error:
        if error.code == EXIT_NOT_FOUND:
            return False
        raise
    try:
        api(f"repos/{repository}/issues/{ticket_id}")
    except SdlcError as error:
        if error.code == EXIT_NOT_FOUND:
            return True
        raise
    return False


def check(ticket_id: str, coordinates: dict, mirror: dict) -> dict:
    """The live fingerprint and what was read to compute it; nothing is downloaded or written."""
    upstream = read_issue(ticket_id, coordinates)
    return {"fingerprint": fingerprint(upstream), "upstream": upstream}


def fetch(ticket_id: str, coordinates: dict, raw_dir: Path) -> dict:
    raw = read_issue(ticket_id, coordinates)
    issue, comments = raw["issue"], raw["comments"]
    parent, sub_issues = raw["parent"], raw["sub_issues"]
    blocked_by, blocking = raw["blocked_by"], raw["blocking"]

    raw_dir.mkdir(parents=True, exist_ok=True)
    attachments = find_attachments(
        [("body", issue["body"])]
        + [(f"comment:{comment['id']}", comment["body"]) for comment in comments]
    )
    proof_comments = {
        f"comment:{comment['id']}" for comment in comments if proof.parse_text(comment["body"])
    }
    outcomes = [
        proof.record_image(attachment)
        if attachment["found_in"] in proof_comments
        else download(attachment, raw_dir)
        for attachment in attachments
    ]

    raw["attachments"] = attachments
    layout.replace_file(raw_dir / "raw.json", layout.json_bytes(raw))

    return {
        "title": issue["title"],
        "state": issue["state"],
        "url": issue["html_url"],
        "fingerprint": fingerprint(raw),
        "comments": comments_of(raw),
        "report": {
            "raw_json": str(raw_dir / "raw.json"),
            "comments": len(comments),
            "relations": {
                "parent": parent is not None,
                "sub_issues": len(sub_issues),
                "blocked_by": len(blocked_by),
                "blocking": len(blocking),
            },
            "attachments": {
                "found": len(attachments),
                "downloaded": outcomes.count("downloaded"),
                "kept": outcomes.count("kept"),
                "failed": [
                    {"url": a["url"], "error": a["error"]}
                    for a in attachments
                    if a.get("error")
                ],
            },
        },
    }


# Pull requests, for `sync`: a repository on GitHub, whatever the ticket's source.

REMOTE = re.compile(
    r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
    r"(?P<owner>[^/\s]+)/(?P<repository>[^/\s]+?)(?:\.git)?/?"
)
PULL_URL = re.compile(
    r"https://github\.com/(?P<owner>[^/\s]+)/(?P<repository>[^/\s]+)/pull/(?P<number>\d+)"
)
PULL_FIELDS = "number,url,state,isDraft,reviewDecision,statusCheckRollup"
FAILING = frozenset(
    {"FAILURE", "ERROR", "TIMED_OUT", "CANCELLED", "ACTION_REQUIRED", "STARTUP_FAILURE"}
)
REVIEWS = {"APPROVED": "approved", "CHANGES_REQUESTED": "changes requested"}


def pull_host(remote_url: str) -> str | None:
    """`{owner}/{repository}` of a GitHub remote; None for any other host."""
    match = REMOTE.fullmatch(remote_url.strip())
    return f"{match['owner']}/{match['repository']}" if match else None


def checks_of(rollup: list[dict]) -> str | None:
    """What a pull request's checks add up to: any failing, any pending, or all passing; None without checks."""
    if not rollup:
        return None
    # A check run reports `status` and `conclusion`; a commit status only `state`.
    outcomes = [item.get("conclusion") or item.get("state") or "" for item in rollup]
    if any(outcome in FAILING for outcome in outcomes):
        return "checks failing"
    pending = any(
        item.get("status", "COMPLETED") != "COMPLETED"
        or outcome in ("", "PENDING", "EXPECTED")
        for item, outcome in zip(rollup, outcomes, strict=True)
    )
    return "checks pending" if pending else "checks passing"


def pull_line(repository: str, pull: dict) -> Line:
    """The record line of a pull request as `gh pr` returns it with `PULL_FIELDS`."""
    status = ["draft"] if pull["isDraft"] else [pull["state"].lower()]
    if status[0] in ("draft", "open"):
        status += [
            part
            for part in (
                checks_of(pull.get("statusCheckRollup") or []),
                REVIEWS.get(pull.get("reviewDecision") or ""),
            )
            if part
        ]
    return Line(
        label=f"{repository}#{pull['number']}",
        url=pull["url"],
        status=", ".join(status),
    )


def pulls_headed_by(repository: str, branch: str) -> list[Line]:
    """The record lines of every pull request, in any state, whose head is `branch`."""
    listed = gh_json(
        [
            "pr",
            "list",
            "--repo",
            repository,
            "--head",
            branch,
            "--state",
            "all",
            "--json",
            PULL_FIELDS,
        ]
    )
    return [pull_line(repository, pull) for pull in listed]


def pull_at(url: str) -> Line | None:
    """The record line of the pull request at `url`; None when it is not a GitHub pull request."""
    match = PULL_URL.fullmatch(url.strip())
    if not match:
        return None
    pull = gh_json(["pr", "view", url, "--json", PULL_FIELDS])
    return pull_line(f"{match['owner']}/{match['repository']}", pull)


CLOSING = (
    "query ClosingPulls($owner:String!,$name:String!,$number:Int!){"
    "repository(owner:$owner,name:$name){issue(number:$number){"
    "closedByPullRequestsReferences(first:50,includeClosedPrs:true){nodes{url}}}}}"
)


def pulls_linked(raw: dict, coordinates: dict) -> list[Line]:
    """
    The pull requests linked to close the issue, merged or not.

    A pull request that only mentions the issue is not linked to it, so it is
    left out: a mention says nothing about delivering the ticket.
    """
    answer = gh_json(
        [
            "api",
            "graphql",
            "-f",
            f"query={CLOSING}",
            "-F",
            f"owner={coordinates['owner']}",
            "-F",
            f"name={coordinates['repository']}",
            "-F",
            f"number={raw['issue']['number']}",
        ]
    )
    nodes = answer["data"]["repository"]["issue"]["closedByPullRequestsReferences"][
        "nodes"
    ]
    return [line for node in nodes if (line := pull_at(node["url"]))]


# Reviews of a pull request, for `review post`.


def pull_state(pull: dict) -> str:
    if pull["merged"]:
        return "merged"
    return "draft" if pull["state"] == "open" and pull["draft"] else pull["state"]


def review_comment(comment: dict, commit: str) -> Comment:
    """
    A review comment, on its lines as they stand at `commit`.

    GitHub moves a comment's `line` as the head moves, and empties it once the
    code is gone; the lines it was left on stay in the `original_` fields.
    """
    left_on = (
        "original_"
        if comment.get("original_commit_id") == commit or not comment.get("line")
        else ""
    )
    start, end = comment.get(f"{left_on}start_line"), comment.get(f"{left_on}line")
    if comment.get("side") == "LEFT":
        # A deleted line is numbered in the old file, and findings are in the new one.
        start = end = None
    return Comment(
        id=comment["id"],
        url=comment["html_url"],
        author=(comment["user"] or {}).get("login"),
        file=comment["path"],
        start=start or end,
        end=end,
        text=comment["body"],
        reply=comment.get("in_reply_to_id") is not None,
    )


def summary_comment(review: dict) -> Comment:
    return Comment(
        id=review["id"],
        url=review["html_url"],
        author=(review["user"] or {}).get("login"),
        file=None,
        start=None,
        end=None,
        text=review["body"],
    )


HUNK = re.compile(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", re.MULTILINE)


def hunks_of(patch: str) -> list[range]:
    """The lines each hunk shows of the new file, the only ones GitHub takes a comment on."""
    return [
        range(int(start), int(start) + int(count or 1))
        for start, count in HUNK.findall(patch)
    ]


class PullPlace(TypedDict):
    api: str
    # The hunks of each file in the diff of the commit reviewed.
    hunks: dict[str, list[range]]


def review_target(url: str, commit: str) -> Target:
    """
    The pull request at `url`, the review comments already on it, and the diff of `commit`.

    Once the head has moved, the pull request's own diff is another commit's,
    so the one reviewed is read by comparing it with the base.
    """
    match = PULL_URL.fullmatch(url.strip())
    if not match:
        raise SdlcError(f"'{url}' is not the URL of a pull request on GitHub")
    base = f"repos/{match['owner']}/{match['repository']}/pulls/{match['number']}"
    pull = api(base)
    if pull["head"]["sha"] == commit:
        files = api(f"{base}/files?per_page=100", paginate=True)
    else:
        repository = f"repos/{match['owner']}/{match['repository']}"
        files = api(f"{repository}/compare/{pull['base']['sha']}...{commit}")["files"]
    return Target(
        url=pull["html_url"],
        title=pull["title"],
        state=pull_state(pull),
        head=pull["head"]["sha"],
        comments=[
            review_comment(comment, commit)
            for comment in api(f"{base}/comments", paginate=True)
        ]
        + [
            summary_comment(review)
            for review in api(f"{base}/reviews", paginate=True)
            # A pending review is a draft only its author sees.
            if review["body"] and review["state"] != "PENDING"
        ],
        place=PullPlace(
            api=base,
            hunks={file["filename"]: hunks_of(file.get("patch") or "") for file in files},
        ),
    )


def lands_inline(target: Target, finding: Finding) -> bool:
    """Whether GitHub takes a comment on these lines: it refuses the whole review for one it does not."""
    return any(
        finding.start in hunk and finding.end in hunk
        for hunk in target.place["hunks"].get(finding.file, [])
    )


def inline_comment(finding: Finding) -> dict:
    placed = {
        "path": finding.file,
        "body": finding.comment,
        "line": finding.end,
        "side": "RIGHT",
    }
    if finding.start != finding.end:
        placed |= {"start_line": finding.start, "start_side": "RIGHT"}
    return placed


def review_writes(target: Target, out: Outgoing) -> list[Write]:
    """The one review that carries every finding; `COMMENT` neither approves nor requests changes."""
    return [
        Write(
            findings=sorted([*out.in_summary, *out.inline]),
            body={
                "commit_id": out.commit,
                "event": "COMMENT",
                # GitHub takes no comment review without a body, so the summary is always in it.
                "body": "\n\n".join([out.summary, *out.sections]),
                "comments": [inline_comment(finding) for finding in out.inline.values()],
            },
        )
    ]


def send_review(target: Target, body: dict) -> dict:
    sent = send(f"{target.place['api']}/reviews", "POST", body)
    return {"id": sent["id"], "url": sent["html_url"]}


# Feedback on a pull request, for `review feedback`.

# REST does not say whether a thread is resolved.
THREADS = (
    "query ReviewThreads($owner:String!,$name:String!,$number:Int!,$after:String){"
    "repository(owner:$owner,name:$name){pullRequest(number:$number){"
    "reviewThreads(first:100,after:$after){pageInfo{hasNextPage endCursor} nodes{"
    "isResolved isOutdated path line startLine originalLine originalStartLine diffSide "
    "comments(first:100){pageInfo{hasNextPage} "
    "nodes{fullDatabaseId url body state author{login}}}}}}}}"
)


def review_threads(match: re.Match[str]) -> list[dict]:
    threads: list[dict] = []
    after: list[str] = []
    while True:
        answer = gh_json(
            [
                "api",
                "graphql",
                "-f",
                f"query={THREADS}",
                "-f",
                f"owner={match['owner']}",
                "-f",
                f"name={match['repository']}",
                "-F",
                f"number={match['number']}",
                *after,
            ]
        )
        found = answer["data"]["repository"]["pullRequest"]["reviewThreads"]
        threads += found["nodes"]
        if not found["pageInfo"]["hasNextPage"]:
            return threads
        after = ["-f", f"after={found['pageInfo']['endCursor']}"]


def thread_item(thread: dict, me: str) -> Item | None:
    """The thread as an item; None when all it holds is a review nobody else sees yet."""
    if thread["comments"]["pageInfo"]["hasNextPage"] and not thread["isResolved"]:
        url = thread["comments"]["nodes"][0]["url"]
        raise SdlcError(f"the thread at {url} has more than 100 comments")
    comments = [
        comment
        for comment in thread["comments"]["nodes"]
        if comment["state"] != "PENDING"
    ]
    if not comments:
        return None
    start, end = thread["startLine"], thread["line"]
    if end is None:
        start, end = thread["originalStartLine"], thread["originalLine"]
    if thread["diffSide"] == "LEFT":
        # A deleted line is numbered in the old file, which is not the one to edit.
        start = end = None
    return Item(
        id=f"thread:{comments[0]['fullDatabaseId']}",
        url=comments[0]["url"],
        file=thread["path"],
        start=start or end,
        end=end,
        outdated=thread["isOutdated"],
        resolved=thread["isResolved"],
        notes=[
            Note(
                author=(comment["author"] or {}).get("login"),
                url=comment["url"],
                text=comment["body"],
                mine=(comment["author"] or {}).get("login") == me,
            )
            for comment in comments
        ],
    )


def comment_item(kind: str, raw: dict, me: str) -> Item:
    """A review body or a conversation comment, which REST returns in one shape."""
    author = (raw["user"] or {}).get("login")
    note = Note(
        author=author,
        url=raw["html_url"],
        text=raw["body"] or "",
        mine=author == me,
    )
    return Item(id=f"{kind}:{raw['id']}", url=note.url, notes=[note])


def read_feedback(url: str) -> Feedback:
    match = PULL_URL.fullmatch(url.strip())
    if not match:
        raise SdlcError(f"'{url}' is not the URL of a pull request on GitHub")
    repository = f"repos/{match['owner']}/{match['repository']}"
    base = f"{repository}/pulls/{match['number']}"
    me = api("user")["login"]
    pull = api(base)
    threads = [
        item for thread in review_threads(match) if (item := thread_item(thread, me))
    ]
    reviews = [
        comment_item("review", review, me)
        for review in api(f"{base}/reviews", paginate=True)
        # A pending review is a draft only its author sees, and most hold no text of their own.
        if (review["body"] or "").strip() and review["state"] != "PENDING"
    ]
    comments = [
        comment_item("comment", comment, me)
        for comment in api(
            f"{repository}/issues/{match['number']}/comments", paginate=True
        )
    ]
    author = (pull["user"] or {}).get("login")
    return Feedback(
        pull=Pull(
            url=pull["html_url"],
            title=pull["title"],
            state=pull_state(pull),
            author=author,
            mine=author == me,
            head=pull["head"]["sha"],
            head_branch=pull["head"]["ref"],
            head_repository=(pull["head"]["repo"] or {}).get("clone_url"),
            base_branch=pull["base"]["ref"],
        ),
        items=threads + reviews + comments,
        place=repository,
    )


def send_reply(found: Feedback, item: Item, text: str) -> str:
    """The URL of the reply: in the item's thread, or else a comment that links back to it."""
    number = found.pull.url.rsplit("/", 1)[-1]
    kind, _, key = item.id.partition(":")
    if kind == "thread":
        path = f"{found.place}/pulls/{number}/comments/{key}/replies"
    else:
        path = f"{found.place}/issues/{number}/comments"
        text = f"In reply to {item.url}\n\n{text}"
    return send(path, "POST", {"body": text})["html_url"]
