"""
Mirror an Azure DevOps work item through the `az` CLI, which holds the
credentials: no token is read, printed or stored here.
"""

import html
import json
import re
import tempfile
from pathlib import Path
from typing import TypedDict
from urllib.parse import parse_qs, quote, unquote, urlparse

from sdlclib import journal, layout, plan, process, proof
from sdlclib.errors import EXIT_NOT_FOUND, SdlcError
from sdlclib.pulls import Line
from sdlclib.review_feedback import Feedback, Item, Note, Pull
from sdlclib.review_post import Comment, Finding, Outgoing, Target, Write

AZ_HINT = "Install the Azure CLI and run `az login`, then try again."
# What `az` prints when the sign-in, not the request, is what failed.
SIGN_IN_MARKERS = ("AADSTS", "az login", "Unauthorized")
NOT_FOUND_MARKERS = ("TF401232", "Not Found", "404")

# The audience a token must be issued for to be accepted by dev.azure.com.
RESOURCE = "499b84ac-1321-427f-aa17-267ca6975798"
SIGN_IN_HINT = f"Sign in with `az login --scope {RESOURCE}/.default`, then try again."

API_VERSION = "7.1"
BATCH_SIZE = 200  # the most work item ids one request accepts
COMMENTS_API_VERSION = "7.1-preview.4"
# The top-level keys of `raw/raw.json` this provider reads; a mirror lacking one is in an older layout.
MIRROR_KEYS = ("work_item", "comments")


def az_rest(
    url: str,
    params: list[str],
    api_version: str,
    output: Path,
    *,
    method: str = "get",
    body: Path | None = None,
) -> None:
    executable = process.find("az")
    if not executable:
        raise SdlcError("the Azure CLI ('az') was not found on PATH", hint=AZ_HINT)
    # Parameters travel as their own arguments: an `&` inside the URL would be
    # read as a command separator by the cmd.exe that runs the `az` shim on Windows.
    command = [
        executable,
        "rest",
        "--resource",
        RESOURCE,
        "--method",
        method,
        "--url",
        url,
        "--output-file",
        str(output),
        "--url-parameters",
        *params,
        f"api-version={api_version}",
    ]
    if body is not None:
        command += ["--body", f"@{body}", "--headers", "Content-Type=application/json"]
    result = process.run(command)
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", "replace").strip()
        if any(marker in detail for marker in SIGN_IN_MARKERS):
            raise SdlcError(
                f"Azure DevOps rejected the sign-in: {detail}", hint=SIGN_IN_HINT
            )
        code = EXIT_NOT_FOUND if any(m in detail for m in NOT_FOUND_MARKERS) else 1
        raise SdlcError(f"`az rest` for {url} failed: {detail}", code)


def get_json(
    url: str, params: list[str] | None = None, api_version: str = API_VERSION
) -> dict:
    # `az` writes to a file because the console codepage it prints in on
    # Windows would turn any non-ASCII character in a ticket into mojibake.
    with tempfile.TemporaryDirectory() as scratch:
        output = Path(scratch) / "response.json"
        az_rest(url, params or [], api_version, output)
        return json.loads(output.read_text(encoding="utf-8"))


def send(
    url: str, *, method: str, params: list[str], api_version: str, payload: dict
) -> dict:
    """
    The decoded answer of an `az rest` call that writes, sending `payload` as its body.

    Never retried, like every call here: a write whose answer was lost may have landed.
    """
    with tempfile.TemporaryDirectory() as scratch:
        body = Path(scratch) / "body.json"
        body.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        output = Path(scratch) / "response.json"
        az_rest(url, params, api_version, output, method=method, body=body)
        return json.loads(output.read_text(encoding="utf-8"))


def comments_url(coordinates: dict, ticket_id: str) -> str:
    return (
        f"https://dev.azure.com/{coordinates['organization']}"
        f"/{quote(coordinates['project'], safe='')}/_apis/wit/workItems/{ticket_id}/comments"
    )


def post_comment(ticket_id: str, coordinates: dict, text: str) -> dict:
    posted = send(
        comments_url(coordinates, ticket_id),
        method="post",
        params=["format=markdown"],
        api_version=COMMENTS_API_VERSION,
        payload={"text": text},
    )
    return {"id": posted["id"]}


def edit_comment(ticket_id: str, coordinates: dict, comment_id: int, text: str) -> None:
    send(
        f"{comments_url(coordinates, ticket_id)}/{comment_id}",
        method="patch",
        params=["format=markdown"],
        api_version=COMMENTS_API_VERSION,
        payload={"text": text},
    )


def attachments_url(coordinates: dict) -> str:
    return (
        f"https://dev.azure.com/{coordinates['organization']}"
        f"/{quote(coordinates['project'], safe='')}/_apis/wit/attachments"
    )


def upload(coordinates: dict, image: dict) -> str:
    """
    The URL Azure DevOps serves an image at, once uploaded; no relation ties it to the work item.

    `az rest --body @file` reads the file as text and corrupts an image, so
    `curl` sends the bytes, signed in with a token `az` issues. The token
    reaches `curl` on its standard input, never on a command line.
    """
    curl = process.find("curl")
    if not curl:
        raise SdlcError("curl was not found on PATH", hint="Install curl, then post the proof again.")
    token = az_token()
    result = process.run(
        [
            curl,
            "--silent",
            "--show-error",
            "--fail-with-body",
            "--request",
            "POST",
            attachments_url(coordinates),
            "--url-query",
            f"fileName={image['name']}",
            "--url-query",
            f"api-version={API_VERSION}",
            "--header",
            "@-",
            "--header",
            "Content-Type: application/octet-stream",
            "--data-binary",
            f"@{image['path']}",
        ],
        input=f"Authorization: Bearer {token}\n".encode(),
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).decode("utf-8", "replace").strip()
        raise SdlcError(f"the upload of {image['name']} failed: {detail}")
    return json.loads(result.stdout.decode("utf-8"))["url"]


def az_token() -> str:
    executable = process.find("az")
    if not executable:
        raise SdlcError("the Azure CLI ('az') was not found on PATH", hint=AZ_HINT)
    result = process.run(
        [
            executable,
            "account",
            "get-access-token",
            "--resource",
            RESOURCE,
            "--query",
            "accessToken",
            "--output",
            "tsv",
        ]
    )
    token = result.stdout.decode("utf-8", "replace").strip()
    if result.returncode != 0 or not token:
        detail = result.stderr.decode("utf-8", "replace").strip()
        raise SdlcError(f"Azure DevOps rejected the sign-in: {detail}", hint=SIGN_IN_HINT)
    return token


def post_proof(
    ticket_id: str,
    coordinates: dict,
    body: str,
    images: list[dict],
    proof_dir: Path,
    pull: bool = False,
) -> dict:
    """
    Post a proof as one Markdown comment, each image uploaded first and shown inline by its URL.

    An image Azure DevOps refuses is named as left out, and the rest is posted.
    """
    uploaded: dict[str, str] = {}
    refused: list[dict] = []
    reason = ""
    for image in images:
        try:
            uploaded[image["reference"]] = upload(coordinates, image)
        except SdlcError as error:
            refused.append(image)
            reason = reason or f"Azure DevOps refused the upload ({error.message})"
    text = proof.retarget(body, uploaded)
    if refused:
        text = proof.text_only(text, refused, reason)
    # Microsoft documents `<details>` for wiki pages only; until a comment is
    # seen to render it, the same content goes under a plain heading.
    posted = post_comment(ticket_id, coordinates, proof.details_as_heading(text))
    return {
        "id": posted["id"],
        "attached": [image["name"] for image in images if image not in refused],
        "dropped": [{"name": image["name"], "reason": reason} for image in refused],
    }


def comment_ids(raw: dict) -> list[int]:
    return [comment["id"] for comment in raw["comments"]]


RELATION_LABELS = {
    "System.LinkTypes.Hierarchy-Reverse": "parent",
    "System.LinkTypes.Hierarchy-Forward": "children",
    "System.LinkTypes.Dependency-Reverse": "predecessors",
    "System.LinkTypes.Dependency-Forward": "successors",
    "System.LinkTypes.Related": "related",
}
SUMMARY_FIELDS = {
    "title": "System.Title",
    "state": "System.State",
    "type": "System.WorkItemType",
}


def related_id(url: str) -> int | None:
    match = re.search(r"/workItems/(\d+)$", url, re.IGNORECASE)
    return int(match.group(1)) if match else None


def summaries(organization_url: str, ids: list[int]) -> dict[int, dict]:
    """Title, state and type of each id, one level deep; what the account cannot read stays empty."""
    found: dict[int, dict] = {}
    for start in range(0, len(ids), BATCH_SIZE):
        batch = ids[start : start + BATCH_SIZE]
        answer = get_json(
            f"{organization_url}/_apis/wit/workitems",
            [
                f"ids={','.join(map(str, batch))}",
                f"fields={','.join(SUMMARY_FIELDS.values())}",
                "errorPolicy=Omit",
            ],
        )
        for item in answer["value"]:
            if item:
                found[item["id"]] = {
                    key: item["fields"].get(field)
                    for key, field in SUMMARY_FIELDS.items()
                }
    return found


def group_relations(organization_url: str, relations: list[dict]) -> dict:
    grouped: dict = {
        "parent": None,
        "children": [],
        "predecessors": [],
        "successors": [],
        "related": [],
        "hyperlinks": [],
        "other": [],
    }
    linked = [
        (RELATION_LABELS[relation["rel"]], related_id(relation["url"]))
        for relation in relations
        if relation["rel"] in RELATION_LABELS
    ]
    details = summaries(
        organization_url, sorted({number for _, number in linked if number})
    )
    empty = dict.fromkeys(SUMMARY_FIELDS)
    for relation in relations:
        label = RELATION_LABELS.get(relation["rel"])
        if label:
            number = related_id(relation["url"])
            entry = {"id": number, **details.get(number, empty)}
            if label == "parent":
                grouped["parent"] = entry
            else:
                grouped[label].append(entry)
        elif relation["rel"] == "Hyperlink":
            grouped["hyperlinks"].append(
                {
                    "url": relation["url"],
                    "comment": relation.get("attributes", {}).get("comment"),
                }
            )
        elif relation["rel"] != "AttachedFile":
            grouped["other"].append(relation)
    return grouped


def all_comments(organization_url: str, project: str, ticket_id: str) -> list[dict]:
    url = f"{organization_url}/{quote(project, safe='')}/_apis/wit/workItems/{ticket_id}/comments"
    comments: list[dict] = []
    params: list[str] = []
    while True:
        page = get_json(url, params, COMMENTS_API_VERSION)
        comments += page["comments"]
        token = page.get("continuationToken")
        if not token:
            return comments
        params = [f"continuationToken={token}"]


ATTACHMENT_URL = re.compile(r"https?://[^\s\"'<>)]*/_apis/wit/attachments/[^\s\"'<>)]*")


def attachment_guid(url: str) -> str:
    return urlparse(url).path.rstrip("/").rsplit("/", 1)[-1]


def belongs_to_organization(url: str, organization: str) -> bool:
    """
    Whether `url` is on the ticket's own organization, the only place `az rest` may be sent.

    `az rest --resource` attaches a bearer token to whatever URL it is given,
    and these URLs come from work item text and comments that anyone with
    access can write. The host is compared exactly after parsing: a prefix or
    a substring test is fooled by `dev.azure.com.evil.example` and by
    `dev.azure.com@evil.example`.
    """
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.netloc != parsed.hostname:
        return False
    if parsed.hostname == "dev.azure.com":
        first_segment = parsed.path.lstrip("/").partition("/")[0]
        return first_segment.casefold() == organization.casefold()
    return parsed.hostname == f"{organization.casefold()}.visualstudio.com"


def find_attachments(
    work_item: dict, comments: list[dict], organization: str
) -> list[dict]:
    """
    Every attachment the work item references, once per attachment id.

    A pasted image is embedded in a field or comment and is not an
    `AttachedFile` relation, so the text is scanned as well. A relation and
    an embed carry different URLs for one file, hence the id, not the URL.
    A URL outside the organization is recorded with the reason it is not
    downloaded; keyed by the URL, it cannot displace a genuine attachment
    that happens to share its id.
    """
    found: dict[str, dict] = {}

    def record(url: str, name: str, found_in: str) -> None:
        attachment = {"url": url, "name": name, "found_in": found_in}
        key = attachment_guid(url)
        if not belongs_to_organization(url, organization):
            attachment.update(
                local_filename=None,
                error=f"not downloaded: the URL is not on the ticket's organization '{organization}'",
            )
            key = url
        found.setdefault(key, attachment)

    for relation in work_item.get("relations") or []:
        if relation["rel"] == "AttachedFile":
            name = relation.get("attributes", {}).get("name") or attachment_guid(
                relation["url"]
            )
            record(relation["url"], name, "relation")

    texts = [
        (f"field:{name}", value)
        for name, value in work_item["fields"].items()
        if isinstance(value, str)
    ]
    for comment in comments:
        for key in ("text", "renderedText"):
            texts.append((f"comment:{comment['id']}", comment.get(key) or ""))
    for found_in, text in texts:
        for url in ATTACHMENT_URL.findall(text):
            url = html.unescape(url)
            names = parse_qs(urlparse(url).query).get("fileName")
            record(url, names[0] if names else attachment_guid(url), found_in)
    return list(found.values())


def download(attachment: dict, raw_dir: Path) -> str:
    """Returns "kept", "downloaded" or "failed", recording the file name or the error on the attachment."""
    if attachment.get("error"):
        return "failed"
    guid = attachment_guid(attachment["url"])
    # ADO names every pasted screenshot `image.png`, so the id names the file;
    # being deterministic, it is also how a refresh recognises what it already holds.
    suffix = re.sub(r"[^A-Za-z0-9.]", "", Path(attachment["name"]).suffix)
    destination = raw_dir / f"{guid}{suffix}"
    if destination.exists():
        attachment["local_filename"] = destination.name
        return "kept"
    try:
        # The query is dropped: an attachment is addressed by its id, and `fileName` only names it.
        az_rest(attachment["url"].partition("?")[0], [], API_VERSION, destination)
    except SdlcError as error:
        destination.unlink(missing_ok=True)
        attachment.update(local_filename=None, error=str(error))
        return "failed"
    attachment["local_filename"] = destination.name
    return "downloaded"


def discover_coordinates(ticket_id: str, known: dict) -> dict:
    """An id names no project; the work item does, and asking an organization-level URL needs none."""
    item = get_json(
        f"https://dev.azure.com/{known['organization']}/_apis/wit/workItems/{ticket_id}",
        ["fields=System.TeamProject"],
    )
    return {
        "organization": known["organization"],
        "project": item["fields"]["System.TeamProject"],
    }


def comments_of(raw: dict) -> list[journal.Comment]:
    return [
        journal.Comment(
            text=comment.get("text") or "",
            author=(comment.get("createdBy") or {}).get("displayName"),
        )
        for comment in raw["comments"]
    ]


# Fields Azure DevOps moves on every revision, a comment's included; they say
# that something changed, never what.
REVISION_FIELDS = frozenset(
    {
        "System.Rev",
        "System.ChangedDate",
        "System.ChangedBy",
        "System.AuthorizedDate",
        "System.AuthorizedAs",
        "System.RevisedDate",
        "System.Watermark",
        "System.PersonId",
        "System.CommentCount",
        "System.History",
    }
)


def signature(raw: dict) -> dict:
    """The work item's content without its journal entries, plan or revision bookkeeping, so sdlc's own comments do not read as a change."""
    work_item = raw["work_item"]
    return {
        "fields": {
            name: value
            for name, value in work_item["fields"].items()
            if name not in REVISION_FIELDS
        },
        "relations": sorted(
            (relation["rel"], relation["url"])
            for relation in work_item.get("relations") or []
        ),
        "comments": [
            (comment["id"], comment.get("text") or "")
            for comment in plan.without_sdlc(raw["comments"], comments_of(raw))
        ],
    }


NAMED_FIELDS = {
    "System.Title": "title",
    "System.State": "state",
    "System.Description": "description",
    # A bug's reproduction steps are its description: many leave System.Description empty.
    "Microsoft.VSTS.TCM.ReproSteps": "description",
    "Microsoft.VSTS.Common.AcceptanceCriteria": "acceptance_criteria",
    "System.Tags": "tags",
}


def fields(raw: dict) -> dict:
    """
    The work item's content by the name `sync` gives a change: the ticket's
    own terms where one fits, else the field's reference name.
    """
    content = signature(raw)
    in_ticket_terms: dict = {name: {} for name in NAMED_FIELDS.values()}
    others: dict = {}
    for field, value in content["fields"].items():
        if field in NAMED_FIELDS:
            in_ticket_terms[NAMED_FIELDS[field]][field] = value
        else:
            others[field] = value
    return {
        **in_ticket_terms,
        "comments": content["comments"],
        "relations": content["relations"],
        **others,
    }


# The state categories Azure DevOps gives a state that ends a work item's life.
FINAL_CATEGORIES = frozenset({"Completed", "Removed"})


def terminal(raw: dict, coordinates: dict) -> tuple[bool, str]:
    """
    Whether the work item is in a final state, and that state.

    A process names its states freely ("Closed", "Done", "Cut"), so the
    state's category, read from its work item type, decides.
    """
    fields = raw["work_item"]["fields"]
    state = fields["System.State"]
    url = (
        f"https://dev.azure.com/{coordinates['organization']}"
        f"/{quote(coordinates['project'], safe='')}/_apis/wit/workitemtypes"
        f"/{quote(fields['System.WorkItemType'], safe='')}/states"
    )
    categories = {item["name"]: item["category"] for item in get_json(url)["value"]}
    return categories.get(state) in FINAL_CATEGORIES, state


def gone(ticket_id: str, coordinates: dict) -> bool:
    """
    Whether the work item itself no longer exists. Azure DevOps answers an
    item the account cannot read alike, so the project reads first.
    """
    organization_url = f"https://dev.azure.com/{coordinates['organization']}"
    try:
        get_json(
            f"{organization_url}/_apis/projects/{quote(coordinates['project'], safe='')}"
        )
    except SdlcError as error:
        if error.code == EXIT_NOT_FOUND:
            return False
        raise
    try:
        get_json(
            f"{organization_url}/_apis/wit/workItems/{ticket_id}", ["fields=System.Rev"]
        )
    except SdlcError as error:
        if error.code == EXIT_NOT_FOUND:
            return True
        raise
    return False


def check(ticket_id: str, coordinates: dict, mirror: dict) -> dict:
    """
    The live revision, in the shape `fetch` records; nothing is downloaded or written.

    A probe that returns no content answers an unmoved revision. Only a moved
    one reads the work item and its comments, to tell a journal post apart.
    """
    organization_url = f"https://dev.azure.com/{coordinates['organization']}"
    item_url = f"{organization_url}/_apis/wit/workItems/{ticket_id}"
    rev = get_json(item_url, ["fields=System.Rev"])["rev"]
    if rev == mirror["work_item"]["rev"]:
        return {"fingerprint": {"rev": rev}}
    upstream = {
        "work_item": get_json(item_url, ["$expand=all"]),
        "comments": all_comments(organization_url, coordinates["project"], ticket_id),
    }
    return {"fingerprint": {"rev": rev}, "upstream": upstream}


def fetch(ticket_id: str, coordinates: dict, raw_dir: Path) -> dict:
    organization = coordinates["organization"]
    project = coordinates["project"]
    organization_url = f"https://dev.azure.com/{organization}"

    work_item = get_json(
        f"{organization_url}/_apis/wit/workItems/{ticket_id}", ["$expand=all"]
    )
    comments = all_comments(organization_url, project, ticket_id)

    relations = group_relations(organization_url, work_item.get("relations") or [])

    attachments = find_attachments(work_item, comments, organization)
    raw_dir.mkdir(parents=True, exist_ok=True)
    proof_comments = {
        f"comment:{comment['id']}" for comment in comments if proof.parse_text(comment.get("text"))
    }
    outcomes = [
        proof.record_image(attachment)
        if attachment["found_in"] in proof_comments
        else download(attachment, raw_dir)
        for attachment in attachments
    ]

    raw = {
        "meta": {
            "organization": organization,
            "project": project,
            "work_item_id": int(ticket_id),
        },
        "work_item": work_item,
        "comments": comments,
        "relations": relations,
        "attachments": attachments,
    }
    layout.replace_file(raw_dir / "raw.json", layout.json_bytes(raw))

    fields = work_item["fields"]
    return {
        "title": fields["System.Title"],
        "state": fields["System.State"],
        "url": f"{organization_url}/{quote(fields['System.TeamProject'], safe='')}"
        f"/_workitems/edit/{ticket_id}",
        "fingerprint": {"rev": work_item["rev"]},
        "comments": comments_of(raw),
        "report": {
            "raw_json": str(raw_dir / "raw.json"),
            "comments": len(comments),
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
            "relations": {
                label: (len(found) if isinstance(found, list) else found is not None)
                for label, found in relations.items()
            },
        },
    }


# Pull requests, for `sync`: a repository on Azure Repos, whatever the ticket's source.

REMOTE = re.compile(
    r"https://(?:[^@/\s]+@)?dev\.azure\.com/(?P<organization>[^/\s]+)/(?P<project>[^/\s]+)/_git/(?P<repository>[^/\s]+?)/?"
    r"|https://(?P<organization_host>[^./\s]+)\.visualstudio\.com/(?P<project_host>[^/\s]+)/_git/(?P<repository_host>[^/\s]+?)/?"
    r"|git@ssh\.dev\.azure\.com:v3/(?P<organization_ssh>[^/\s]+)/(?P<project_ssh>[^/\s]+)/(?P<repository_ssh>[^/\s]+?)"
)
PULL_URL = re.compile(
    r"https://dev\.azure\.com/(?P<organization>[^/\s]+)/(?P<project>[^/\s]+)"
    r"/_git/(?P<repository>[^/\s]+)/pullrequest/(?P<number>\d+)"
)
PULL_STATES = {"active": "open", "completed": "merged", "abandoned": "closed"}


class Place(TypedDict):
    """Where a repository's pull requests live on Azure Repos."""

    organization: str
    project: str
    repository: str


def pull_host(remote_url: str) -> Place | None:
    """The organization, project and repository of an Azure Repos remote; None for any other host."""
    match = REMOTE.fullmatch(remote_url.strip())
    if not match:
        return None
    # Each remote form names its parts in groups of its own, as `project_ssh`.
    matched = {name: value for name, value in match.groupdict().items() if value}

    def part(coordinate: str) -> str:
        return unquote(
            next(
                value for name, value in matched.items() if name.startswith(coordinate)
            )
        )

    return Place(
        organization=part("organization"),
        project=part("project"),
        repository=part("repository"),
    )


def project_url(place: Place) -> str:
    return (
        f"https://dev.azure.com/{quote(place['organization'], safe='')}"
        f"/{quote(place['project'], safe='')}"
    )


def pulls_url(place: Place) -> str:
    """The REST endpoint that lists the repository's pull requests, and reads one under `/{id}`."""
    repository = quote(place["repository"], safe="")
    return f"{project_url(place)}/_apis/git/repositories/{repository}/pullrequests"


def review_of(reviewers: list[dict]) -> str | None:
    """The review a pull request's reviewers' votes add up to; None before anyone votes."""
    votes = {reviewer.get("vote") for reviewer in reviewers}
    if -10 in votes:
        return "rejected"
    if -5 in votes:
        return "waiting for author"
    if votes & {10, 5}:
        return "approved"
    return None


def pull_line(place: Place, pull: dict) -> Line:
    """The record line of a pull request as the REST API returns it."""
    status = (
        ["draft"]
        if pull.get("isDraft")
        else [PULL_STATES.get(pull["status"], pull["status"])]
    )
    if status[0] in ("draft", "open"):
        review = review_of(pull.get("reviewers") or [])
        status += [review] if review else []
    number = pull["pullRequestId"]
    repository = quote(place["repository"], safe="")
    return Line(
        label=f"{place['project']}/{place['repository']}!{number}",
        url=f"{project_url(place)}/_git/{repository}/pullrequest/{number}",
        status=", ".join(status),
    )


def pulls_headed_by(place: Place, branch: str) -> list[Line]:
    """The record lines of every pull request, in any state, whose source is `branch`."""
    listed = get_json(
        pulls_url(place),
        [
            f"searchCriteria.sourceRefName=refs/heads/{branch}",
            "searchCriteria.status=all",
        ],
    )
    return [pull_line(place, pull) for pull in listed["value"]]


def pull_place(url: str) -> tuple[Place, str] | None:
    """Where the pull request at `url` lives, and its number; None when it is not an Azure Repos pull request."""
    match = PULL_URL.fullmatch(url.strip())
    if not match:
        return None
    place = Place(
        organization=unquote(match["organization"]),
        project=unquote(match["project"]),
        repository=unquote(match["repository"]),
    )
    return place, match["number"]


def pull_at(url: str) -> Line | None:
    """The record line of the pull request at `url`; None when it is not an Azure Repos pull request."""
    found = pull_place(url)
    if not found:
        return None
    place, number = found
    return pull_line(place, get_json(f"{pulls_url(place)}/{number}"))


PULL_LINK = re.compile(
    r"vstfs:///Git/PullRequestId/[^/%]+%2F[^/%]+%2F(?P<number>\d+)", re.IGNORECASE
)


def pulls_linked(raw: dict, coordinates: dict) -> list[Line]:
    """
    The pull requests the work item links to natively (its `ArtifactLink` relations).

    A link names the project and repository by id only, so each pull request is
    read by its number at the organization, which names both.
    """
    organization = coordinates["organization"]
    lines: list[Line] = []
    for relation in raw["work_item"].get("relations") or []:
        match = PULL_LINK.fullmatch(relation.get("url") or "")
        if relation.get("rel") != "ArtifactLink" or not match:
            continue
        pull = get_json(
            f"https://dev.azure.com/{quote(organization, safe='')}"
            f"/_apis/git/pullrequests/{match['number']}"
        )
        repository = pull["repository"]
        place = Place(
            organization=organization,
            project=repository["project"]["name"],
            repository=repository["name"],
        )
        lines.append(pull_line(place, pull))
    return lines


# Reviews of a pull request, for `review post`.

CHANGES_PAGE = 2000  # the most changes one request returns


class ReviewPlace(TypedDict):
    api: str
    # The iteration whose source is the commit reviewed.
    iteration: int
    # The tracking id of each file that iteration changes and still has.
    changes: dict[str, int]


def changed_files(pull_api: str, iteration: int) -> dict[str, int]:
    """Each file the iteration changes from the target branch, with its tracking id; deleted files are left out."""
    changes: dict[str, int] = {}
    skip = 0
    while True:
        page = get_json(
            f"{pull_api}/iterations/{iteration}/changes",
            [f"$skip={skip}", f"$top={CHANGES_PAGE}"],
        )
        changes |= {
            entry["item"]["path"].lstrip("/"): entry["changeTrackingId"]
            for entry in page["changeEntries"]
            if "delete" not in entry["changeType"]
        }
        skip = page.get("nextSkip") or 0
        if not skip:
            return changes


def is_written(comment: dict) -> bool:
    """Whether a person or a bot wrote it and it is still there: not Azure DevOps's own message."""
    return not comment.get("isDeleted") and comment.get("commentType") != "system"


def thread_comments(thread: dict) -> list[Comment]:
    """What people wrote in a thread; the messages Azure DevOps writes itself are left out."""
    context = thread.get("threadContext") or {}
    start = (context.get("rightFileStart") or {}).get("line")
    end = (context.get("rightFileEnd") or {}).get("line")
    path = context.get("filePath")
    return [
        Comment(
            id=thread["id"],
            url=None,
            author=(comment.get("author") or {}).get("displayName"),
            file=path.lstrip("/") if path else None,
            start=start,
            end=end,
            text=comment.get("content") or "",
            reply=position > 0,
        )
        for position, comment in enumerate(thread["comments"])
        if is_written(comment)
    ]


def review_target(url: str, commit: str) -> Target:
    """The pull request at `url`, the threads already on it, and the iteration `commit` is the source of."""
    found = pull_place(url)
    if not found:
        raise SdlcError(f"'{url}' is not the URL of a pull request on Azure Repos")
    place, number = found
    pull_api = f"{pulls_url(place)}/{number}"
    pull = get_json(pull_api)
    sources = {
        iteration["id"]: iteration["sourceRefCommit"]["commitId"]
        for iteration in get_json(f"{pull_api}/iterations")["value"]
    }
    iteration = max(
        (each for each, source in sources.items() if source == commit), default=None
    )
    if iteration is None:
        raise SdlcError(
            f"{commit} was never the head of {url}",
            hint="Azure DevOps places a comment on an iteration, one per push: "
            "review the commit of one.",
        )
    # Asked for an iteration, Azure DevOps answers each thread on its lines there.
    threads = get_json(f"{pull_api}/threads", [f"$iteration={iteration}"])["value"]
    state = PULL_STATES.get(pull["status"], pull["status"])
    return Target(
        url=url.strip(),
        title=pull["title"],
        state="draft" if state == "open" and pull.get("isDraft") else state,
        head=sources[max(sources)],
        comments=[
            comment
            for thread in threads
            if not thread.get("isDeleted")
            for comment in thread_comments(thread)
        ],
        place=ReviewPlace(
            api=pull_api,
            iteration=iteration,
            changes=changed_files(pull_api, iteration),
        ),
    )


def lands_inline(target: Target, finding: Finding) -> bool:
    """Whether a thread can sit on the finding's lines: any line of a file the pull request changes."""
    return finding.file in target.place["changes"]


def thread_body(text: str) -> dict:
    # 1 is a text comment, and an active thread.
    return {
        "comments": [{"parentCommentId": 0, "content": text, "commentType": 1}],
        "status": 1,
    }


def finding_thread(place: ReviewPlace, finding: Finding) -> dict:
    iteration = place["iteration"]
    return thread_body(finding.comment) | {
        "threadContext": {
            "filePath": f"/{finding.file}",
            "rightFileStart": {"line": finding.start, "offset": 1},
            "rightFileEnd": {"line": finding.end, "offset": 1},
        },
        "pullRequestThreadContext": {
            "changeTrackingId": place["changes"][finding.file],
            # The same iteration twice compares it with the target branch, the diff reviewed.
            "iterationContext": {
                "firstComparingIteration": iteration,
                "secondComparingIteration": iteration,
            },
        },
    }


def review_writes(target: Target, out: Outgoing) -> list[Write]:
    """One thread for the summary, then one per finding that sits on its lines; no vote is ever set."""
    writes = [
        Write(findings=[position], body=finding_thread(target.place, finding))
        for position, finding in out.inline.items()
    ]
    parts = [*([] if out.summary_there else [out.summary]), *out.sections]
    if parts:
        summary = thread_body("\n\n".join(parts))
        # First and required, so a rerun never finds the findings without their summary.
        writes.insert(0, Write(findings=[*out.in_summary], body=summary, required=True))
    return writes


def send_review(target: Target, body: dict) -> dict:
    sent = send(
        f"{target.place['api']}/threads",
        method="post",
        params=[],
        api_version=API_VERSION,
        payload=body,
    )
    return {"id": sent["id"], "url": None}


# Feedback on a pull request, for `review feedback`.

# A thread with no status, as a bot may post one through REST, is not one of these.
CLOSED_THREADS = ("fixed", "wontFix", "closed", "byDesign")


def signed_in_user(organization: str) -> str:
    url = f"https://dev.azure.com/{quote(organization, safe='')}/_apis/connectionData"
    # The resource has no released version.
    return get_json(url, api_version=f"{API_VERSION}-preview")["authenticatedUser"][
        "id"
    ]


def thread_item(thread: dict, pull_url: str, me: str) -> Item | None:
    """The thread as an item; None when nobody's words are left in it."""
    comments = [comment for comment in thread["comments"] if is_written(comment)]
    if thread.get("isDeleted") or not comments:
        return None
    context = thread.get("threadContext") or {}
    path = context.get("filePath")
    return Item(
        id=f"thread:{thread['id']}",
        url=f"{pull_url}?discussionId={thread['id']}",
        file=path.lstrip("/") if path else None,
        start=(context.get("rightFileStart") or {}).get("line"),
        end=(context.get("rightFileEnd") or {}).get("line"),
        resolved=thread.get("status") in CLOSED_THREADS,
        notes=[
            Note(
                author=(comment.get("author") or {}).get("displayName"),
                url=None,
                text=comment.get("content") or "",
                mine=(comment.get("author") or {}).get("id") == me,
            )
            for comment in comments
        ],
    )


def read_feedback(url: str) -> Feedback:
    found = pull_place(url)
    if not found:
        raise SdlcError(f"'{url}' is not the URL of a pull request on Azure Repos")
    place, number = found
    pull_api = f"{pulls_url(place)}/{number}"
    me = signed_in_user(place["organization"])
    pull = get_json(pull_api)
    latest = max(
        get_json(f"{pull_api}/iterations")["value"], key=lambda each: each["id"]
    )
    # Asked for an iteration, Azure DevOps answers each thread on its lines there.
    threads = get_json(f"{pull_api}/threads", [f"$iteration={latest['id']}"])["value"]
    state = PULL_STATES.get(pull["status"], pull["status"])
    author = pull.get("createdBy") or {}
    fork = (pull.get("forkSource") or {}).get("repository")
    repository = quote(place["repository"], safe="")
    return Feedback(
        pull=Pull(
            url=url.strip(),
            title=pull["title"],
            state="draft" if state == "open" and pull.get("isDraft") else state,
            author=author.get("displayName"),
            mine=author.get("id") == me,
            head=latest["sourceRefCommit"]["commitId"],
            head_branch=pull["sourceRefName"].removeprefix("refs/heads/"),
            head_repository=fork.get("remoteUrl")
            if fork
            else f"{project_url(place)}/_git/{repository}",
            base_branch=pull["targetRefName"].removeprefix("refs/heads/"),
        ),
        items=[
            item for thread in threads if (item := thread_item(thread, url.strip(), me))
        ],
        place=pull_api,
    )


def send_reply(found: Feedback, item: Item, text: str) -> str:
    """The URL of the thread replied in. The thread's status is never sent, so it stays as it is."""
    thread = item.id.partition(":")[2]
    send(
        f"{found.place}/threads/{thread}/comments",
        method="post",
        params=[],
        api_version=API_VERSION,
        # 1 is the thread's first comment, and then a text comment.
        payload={"parentCommentId": 1, "content": text, "commentType": 1},
    )
    return f"{found.pull.url}?discussionId={thread}"
