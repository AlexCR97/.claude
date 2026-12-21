"""`sync` keeps a ticket's mirror and its pull request record current, in one call a skill makes at its start."""

import re
from pathlib import Path

import pytest

GITHUB = "acme/billing-app/github/1234"

WARNING = (
    "> [!WARNING]\n"
    "> Local copy of this ticket's plan comment: https://github.com/acme/billing-app/issues/1234."
    " Do not edit it: `fetch` overwrites this file.\n"
    "> Change the plan with `/sdlc:plan`, or with `plan publish`.\n"
    "\n"
)


@pytest.fixture
def bound(write_config):
    write_config(
        "acme/namespace.json",
        {"sources": {"github": {"owner": "acme"}, "ado": {"organization": "acme"}}},
    )
    write_config(
        "acme/billing-app/product.json",
        {
            "sources": {
                "github": {"repository": "billing-app"},
                "ado": {"project": "billing-app"},
            }
        },
    )


def raw_of(sdlc_home: Path, ticket: str) -> bytes:
    return (sdlc_home / ticket / "raw" / "raw.json").read_bytes()


def test_an_unchanged_ticket_is_not_refreshed_and_names_no_field(
    run_cli, bound, stub_issue, sdlc_home
):
    stub_issue()
    run_cli("fetch", "github:1234")
    mirror = raw_of(sdlc_home, GITHUB)

    result = run_cli("sync", "github:1234")

    assert result.code == 0, result.err
    report = result.json
    assert report["upstream"] == {
        "status": "unchanged",
        "refreshed": False,
        "fields": [],
        "journal": [],
    }
    assert report["changed"] is False
    assert raw_of(sdlc_home, GITHUB) == mirror


ENTRY = "# Journal entry - 2026-11-25 10:00 UTC\n\n**Next:** write the cache test\n"


def posted(name: str) -> dict:
    return {
        "id": 77,
        "body": f"sdlc-journal-entry `{name}`\n\n{ENTRY}",
        "user": {"login": "pablo"},
    }


def test_a_ticket_whose_only_change_is_this_machines_journal_post_is_not_refreshed(
    run_cli, bound, stub_issue, sdlc_home
):
    stub_issue()
    run_cli("fetch", "github:1234")
    mirror = raw_of(sdlc_home, GITHUB)
    name = "2026-11-25T10-00-00Z.md"
    stub_issue(comments=[posted(name)])
    assert run_cli("fetch", "github:1234", "--journal").code == 0

    result = run_cli("sync", "github:1234")

    assert result.code == 0, result.err
    assert result.json["upstream"]["status"] == "journal_only"
    assert result.json["upstream"]["refreshed"] is False
    assert result.json["changed"] is False
    assert raw_of(sdlc_home, GITHUB) == mirror


def test_a_journal_entry_posted_from_elsewhere_refreshes_the_mirror_and_is_named(
    run_cli, bound, stub_issue, sdlc_home
):
    stub_issue()
    run_cli("fetch", "github:1234")
    name = "2026-11-25T10-00-00Z.md"
    stub_issue(comments=[posted(name)])

    result = run_cli("sync", "github:1234")

    assert result.code == 0, result.err
    upstream = result.json["upstream"]
    assert upstream["status"] == "journal_unmirrored"
    assert upstream["refreshed"] is True
    assert upstream["fields"] == []
    assert upstream["journal"] == [name]
    assert result.json["changed"] is True
    assert (sdlc_home / GITHUB / "journal" / name).read_text(encoding="utf-8") == ENTRY


BODY = "Lookups are slow.\n\n## Acceptance Criteria\n\n- [ ] p95 under 50 ms\n\n## Notes\n\nSee the dashboard."


@pytest.mark.parametrize(
    ("edit", "fields"),
    [
        (
            {"body": BODY.replace("Lookups are slow.", "Lookups time out.")},
            ["description"],
        ),
        ({"body": BODY.replace("50 ms", "20 ms")}, ["acceptance_criteria"]),
        ({"body": BODY.replace("the dashboard", "Grafana")}, ["description"]),
        (
            {"title": "Cache every ledger lookup", "labels": [{"name": "bug"}]},
            ["title", "labels"],
        ),
    ],
)
def test_a_ticket_changed_upstream_is_refreshed_and_names_the_fields_that_changed(
    run_cli, bound, stub_issue, sdlc_home, edit, fields
):
    stub_issue(issue={"body": BODY})
    run_cli("fetch", "github:1234")
    stub_issue(issue={"body": BODY, **edit})

    result = run_cli("sync", "github:1234")

    assert result.code == 0, result.err
    upstream = result.json["upstream"]
    assert upstream["status"] == "changed"
    assert upstream["refreshed"] is True
    assert upstream["fields"] == fields
    assert result.json["changed"] is True
    record = (sdlc_home / GITHUB / "ticket.json").read_text(encoding="utf-8")
    assert edit.get("title", "Cache the ledger lookup") in record


def test_a_mirror_in_an_older_layout_is_refreshed_without_naming_fields(
    run_cli, bound, stub_issue, sdlc_home
):
    stub_issue()
    run_cli("fetch", "github:1234")
    raw = sdlc_home / GITHUB / "raw" / "raw.json"
    raw.write_text('{"meta": {}, "issue": {}, "comments": []}', encoding="utf-8")

    result = run_cli("sync", "github:1234")

    assert result.code == 0, result.err
    upstream = result.json["upstream"]
    assert upstream["status"] == "stale_mirror"
    assert upstream["refreshed"] is True
    assert upstream["fields"] == []
    assert '"parent"' in raw.read_text(encoding="utf-8")


def test_a_new_comment_upstream_is_named_as_a_changed_field(run_cli, bound, stub_issue):
    stub_issue()
    run_cli("fetch", "github:1234")
    stub_issue(comments=[{"id": 9, "body": "Use Redis.", "user": {"login": "ana"}}])

    result = run_cli("sync", "github:1234")

    assert result.json["upstream"]["fields"] == ["comments"]


ADO = "acme/billing-app/ado/1234"
CRITERIA = "Microsoft.VSTS.Common.AcceptanceCriteria"


def probe(az_stub, rev: int) -> None:
    az_stub.respond(
        "https://dev.azure.com/acme/_apis/wit/workItems/1234?fields=System.Rev",
        {"id": 1234, "rev": rev, "fields": {"System.Rev": rev}},
    )


@pytest.mark.parametrize(
    ("edit", "fields"),
    [
        ({CRITERIA: "<ul><li>p95 under 20 ms</li></ul>"}, ["acceptance_criteria"]),
        ({"System.Description": "<div>Lookups time out.</div>"}, ["description"]),
        ({"System.Tags": "cache; perf"}, ["tags"]),
        ({"System.AssignedTo": "Ana"}, ["System.AssignedTo"]),
    ],
)
def test_a_work_item_changed_upstream_names_its_fields_in_the_tickets_terms(
    run_cli, bound, stub_work_item, az_stub, edit, fields
):
    original = {CRITERIA: "<ul><li>p95 under 50 ms</li></ul>"}
    stub_work_item(fields=original)
    assert run_cli("fetch", "ado:1234").code == 0
    stub_work_item(fields={**original, **edit}, rev=9)
    probe(az_stub, 9)

    result = run_cli("sync", "ado:1234")

    assert result.code == 0, result.err
    assert result.json["upstream"]["status"] == "changed"
    assert result.json["upstream"]["fields"] == fields


def test_a_refresh_that_fails_while_writing_the_mirror_leaves_it_whole(
    run_cli, bound, stub_work_item, az_stub, sdlc_home
):
    stub_work_item()
    assert run_cli("sync", "ado:1234").code == 0
    mirror = raw_of(sdlc_home, ADO)
    # A lone surrogate reads as JSON but cannot be written as UTF-8: the write fails partway.
    stub_work_item(fields={"System.Description": "\ud800"}, rev=9)
    probe(az_stub, 9)

    result = run_cli("sync", "ado:1234")

    assert result.code != 0
    assert "Traceback" not in result.err
    assert raw_of(sdlc_home, ADO) == mirror
    assert not (sdlc_home / ADO / "pulls.md").exists()


BRANCH = "feat/1234-cache-ledger"
PULL = "https://github.com/acme/billing-app/pull/12"


def write_plan(
    ticket_dir: Path, *worktrees: tuple[str, str, Path], pulls: tuple[str, ...] = ()
) -> None:
    rows = "\n".join(
        f"| {repository} | {branch} | linked | `{path}` |"
        for repository, branch, path in worktrees
    )
    listed = "".join(f"- {url}\n" for url in pulls) or "None yet.\n"
    (ticket_dir / "plan.md").write_text(
        "# Implementation Plan - [github:1234: Cache](https://example.test)\n\n"
        "## Workspace\n\n### Worktrees\n\n"
        "| Repository | Branch | Kind | Path |\n| --- | --- | --- | --- |\n"
        f"{rows}\n\n## Pull requests\n\n{listed}\n## Phase 1: Build\n",
        encoding="utf-8",
    )


def pull(number: int = 12, **parts) -> dict:
    return {
        "number": number,
        "url": f"https://github.com/acme/billing-app/pull/{number}",
        "state": "OPEN",
        "isDraft": False,
        "reviewDecision": "",
        "statusCheckRollup": [],
        **parts,
    }


@pytest.fixture
def github_ticket(run_cli, bound, stub_issue, sdlc_home) -> Path:
    stub_issue()
    assert run_cli("fetch", "github:1234").code == 0
    return sdlc_home / GITHUB


@pytest.fixture
def on_github(repository):
    repository.git("checkout", "-b", BRANCH)
    repository.git(
        "remote", "set-url", "origin", "https://github.com/acme/billing-app.git"
    )
    return repository


def test_pull_requests_headed_by_a_workspace_branch_are_recorded_with_their_status(
    run_cli, github_ticket, on_github, gh_stub
):
    write_plan(github_ticket, ("billing-app", BRANCH, on_github.path))
    gh_stub.respond(
        f"pr list acme/billing-app {BRANCH}",
        [
            pull(
                reviewDecision="APPROVED",
                statusCheckRollup=[{"status": "COMPLETED", "conclusion": "SUCCESS"}],
            )
        ],
    )

    result = run_cli("sync", "github:1234")

    assert result.code == 0, result.err
    assert result.json["pulls"]["lines"] == [
        {
            "label": "acme/billing-app#12",
            "url": PULL,
            "status": "open, checks passing, approved",
        }
    ]
    assert not (github_ticket / "pulls.md").exists()


@pytest.mark.parametrize(
    ("parts", "status"),
    [
        ({"isDraft": True}, "draft"),
        (
            {"statusCheckRollup": [{"status": "COMPLETED", "conclusion": "FAILURE"}]},
            "open, checks failing",
        ),
        (
            {
                "statusCheckRollup": [
                    {"status": "IN_PROGRESS", "conclusion": ""},
                    {"state": "SUCCESS"},
                ],
                "reviewDecision": "CHANGES_REQUESTED",
            },
            "open, checks pending, changes requested",
        ),
        (
            {
                "state": "MERGED",
                "reviewDecision": "APPROVED",
                "statusCheckRollup": [{"status": "COMPLETED", "conclusion": "SUCCESS"}],
            },
            "merged",
        ),
        ({"state": "CLOSED"}, "closed"),
    ],
)
def test_a_pull_requests_status_is_the_hosts_own(
    run_cli, github_ticket, on_github, gh_stub, parts, status
):
    write_plan(github_ticket, ("billing-app", BRANCH, on_github.path))
    gh_stub.respond(f"pr list acme/billing-app {BRANCH}", [pull(**parts)])

    result = run_cli("sync", "github:1234")

    assert result.json["pulls"]["lines"][0]["status"] == status


def test_a_protected_branch_in_the_workspace_is_not_asked_about(
    run_cli, github_ticket, repository, gh_stub
):
    repository.git(
        "remote", "set-url", "origin", "https://github.com/acme/billing-app.git"
    )
    write_plan(github_ticket, ("billing-app", "main", repository.path))

    result = run_cli("sync", "github:1234")

    assert result.code == 0, result.err
    assert result.json["pulls"]["lines"] == []
    assert result.json["pulls"]["skipped"][0]["branch"] == "main"
    assert not any(call[:2] == ["pr", "list"] for call in gh_stub.calls)


def test_a_pull_request_in_the_plan_and_one_named_are_read_live_beside_those_found(
    run_cli, github_ticket, on_github, gh_stub
):
    recorded = "https://github.com/acme/ledger/pull/3"
    named = "https://github.com/acme/ledger/pull/4"
    write_plan(
        github_ticket, ("billing-app", BRANCH, on_github.path), pulls=(recorded,)
    )
    gh_stub.respond(f"pr list acme/billing-app {BRANCH}", [pull()])
    gh_stub.respond(f"pr view {recorded}", pull(3, url=recorded, state="MERGED"))
    gh_stub.respond(f"pr view {named}", pull(4, url=named))

    result = run_cli("sync", "github:1234", "--pull", named)

    assert result.code == 0, result.err
    assert result.json["pulls"]["lines"] == [
        {"label": "acme/ledger#3", "url": recorded, "status": "merged"},
        {"label": "acme/ledger#4", "url": named, "status": "open"},
        {"label": "acme/billing-app#12", "url": PULL, "status": "open"},
    ]
    assert result.json["pulls"]["changed"] is True


def test_a_failure_exits_with_its_error_and_leaves_the_mirror_as_it_was(
    run_cli, github_ticket, on_github, gh_stub, stub_issue, sdlc_home
):
    write_plan(github_ticket, ("billing-app", BRANCH, on_github.path))
    mirror = raw_of(sdlc_home, GITHUB)
    stub_issue(issue={"title": "Cache every ledger lookup"})
    gh_stub.fail(
        f"pr list acme/billing-app {BRANCH}", "error connecting to api.github.com"
    )

    result = run_cli("sync", "github:1234")

    assert result.code == 1
    assert "error connecting to api.github.com" in result.err
    assert raw_of(sdlc_home, GITHUB) == mirror


def test_a_failure_writes_no_record(run_cli, github_ticket, gh_stub):
    gh_stub.fail("auth status", "You are not logged into any GitHub hosts.")

    result = run_cli("sync", "github:1234")

    assert result.code == 1
    assert not (github_ticket / "pulls.md").exists()


def test_a_url_that_is_no_pull_request_is_refused_before_anything_is_read(
    run_cli, github_ticket, gh_stub
):
    calls = len(gh_stub.calls)

    result = run_cli("sync", "github:1234", "--pull", "https://example.test/12")

    assert result.code == 1
    assert "is not the URL of a pull request" in result.err
    assert len(gh_stub.calls) == calls


REPOS = (
    "https://dev.azure.com/acme/billing-app/_apis/git/repositories/ledger/pullrequests"
)


def azure_pull(number: int = 31, **parts) -> dict:
    return {
        "pullRequestId": number,
        "status": "active",
        "isDraft": False,
        "reviewers": [],
        "repository": {"name": "ledger", "project": {"name": "billing-app"}},
        **parts,
    }


@pytest.mark.parametrize(
    ("parts", "status"),
    [
        ({"reviewers": [{"vote": 10}, {"vote": 0}]}, "open, approved"),
        ({"reviewers": [{"vote": 5}, {"vote": -5}]}, "open, waiting for author"),
        ({"reviewers": [{"vote": -10}, {"vote": 10}]}, "open, rejected"),
        ({"isDraft": True}, "draft"),
        ({"status": "completed", "reviewers": [{"vote": 10}]}, "merged"),
        ({"status": "abandoned"}, "closed"),
    ],
)
def test_pull_requests_on_azure_repos_are_found_from_the_workspace_branches(
    run_cli, bound, stub_work_item, az_stub, repository, sdlc_home, parts, status
):
    stub_work_item()
    assert run_cli("fetch", "ado:1234").code == 0
    probe(az_stub, 7)
    repository.git("checkout", "-b", BRANCH)
    repository.git(
        "remote",
        "set-url",
        "origin",
        "https://acme@dev.azure.com/acme/billing-app/_git/ledger",
    )
    write_plan(sdlc_home / ADO, ("ledger", BRANCH, repository.path))
    az_stub.respond(
        f"{REPOS}?searchCriteria.sourceRefName=refs/heads/{BRANCH}&searchCriteria.status=all",
        {"value": [azure_pull(**parts)], "count": 1},
    )

    result = run_cli("sync", "ado:1234")

    assert result.code == 0, result.err
    assert result.json["upstream"]["status"] == "unchanged"
    assert result.json["pulls"]["lines"] == [
        {
            "label": "billing-app/ledger!31",
            "url": "https://dev.azure.com/acme/billing-app/_git/ledger/pullrequest/31",
            "status": status,
        }
    ]


def test_a_recorded_azure_repos_pull_request_is_refreshed_by_its_url(
    run_cli, bound, stub_work_item, az_stub, sdlc_home
):
    stub_work_item()
    assert run_cli("fetch", "ado:1234").code == 0
    probe(az_stub, 7)
    url = "https://dev.azure.com/acme/billing-app/_git/ledger/pullrequest/31"
    az_stub.respond(f"{REPOS}/31", azure_pull(status="completed"))

    result = run_cli("sync", "ado:1234", "--pull", url)

    assert result.code == 0, result.err
    assert result.json["pulls"]["lines"] == [
        {"label": "billing-app/ledger!31", "url": url, "status": "merged"}
    ]


def test_a_local_ticket_has_nothing_upstream_and_still_records_its_pull_requests(
    run_cli, bound, make_ticket, write_config, on_github, gh_stub
):
    directory = make_ticket("acme", "billing-app", "local", "cache-ledger")
    write_config(
        "acme/billing-app/local/cache-ledger/ticket.json",
        {"source": "local", "id": "cache-ledger"},
    )
    write_plan(directory, ("billing-app", BRANCH, on_github.path))
    gh_stub.respond(f"pr list acme/billing-app {BRANCH}", [pull()])

    result = run_cli("sync", "local:cache-ledger")

    assert result.code == 0, result.err
    assert result.json["upstream"] == {
        "status": "local",
        "refreshed": False,
        "fields": [],
        "journal": [],
    }
    assert [line["url"] for line in result.json["pulls"]["lines"]] == [PULL]


def test_a_plan_edited_elsewhere_refreshes_plan_md_and_names_no_field(
    run_cli, bound, stub_issue, sdlc_home
):
    plan = lambda text: {
        "id": 901,
        "body": f"sdlc-plan\n\n{text}",
        "user": {"login": "pablo"},
    }
    stub_issue(comments=[plan("# Plan\n\nold\n")])
    run_cli("fetch", "github:1234")
    stub_issue(comments=[plan("# Plan\n\nnew\n")])

    result = run_cli("sync", "github:1234")

    assert result.code == 0, result.err
    assert result.json["upstream"]["status"] == "plan_changed"
    assert result.json["upstream"]["refreshed"] is True
    assert result.json["upstream"]["fields"] == []
    assert (sdlc_home / GITHUB / "plan.md").read_text(
        encoding="utf-8"
    ) == WARNING + "# Plan\n\nnew\n"


PROJECT_ID = "7c1a0f6e-0000-4000-8000-000000000001"
REPOSITORY_ID = "9d2b1e7f-0000-4000-8000-000000000002"


def test_a_pull_request_linked_to_a_work_item_is_found_from_the_link(
    run_cli, bound, stub_work_item, az_stub
):
    stub_work_item(
        relations=[
            {
                "rel": "ArtifactLink",
                "url": f"vstfs:///Git/PullRequestId/{PROJECT_ID}%2F{REPOSITORY_ID}%2F31",
                "attributes": {"name": "Pull Request"},
            }
        ]
    )
    assert run_cli("fetch", "ado:1234").code == 0
    probe(az_stub, 7)
    az_stub.respond(
        "https://dev.azure.com/acme/_apis/git/pullrequests/31",
        azure_pull(status="active", reviewers=[{"vote": 10}]),
    )

    result = run_cli("sync", "ado:1234")

    assert result.code == 0, result.err
    assert result.json["pulls"]["lines"] == [
        {
            "label": "billing-app/ledger!31",
            "url": "https://dev.azure.com/acme/billing-app/_git/ledger/pullrequest/31",
            "status": "open, approved",
        }
    ]


def test_a_pull_request_that_closes_a_github_issue_is_found_from_the_link(
    run_cli, bound, stub_issue, gh_stub
):
    closing = "https://github.com/acme/ledger/pull/5"
    stub_issue(closed_by=[closing])
    assert run_cli("fetch", "github:1234").code == 0
    gh_stub.respond(f"pr view {closing}", pull(5, url=closing))

    result = run_cli("sync", "github:1234")

    assert result.code == 0, result.err
    assert result.json["pulls"]["lines"] == [
        {"label": "acme/ledger#5", "url": closing, "status": "open"}
    ]
    assert not any("timeline" in " ".join(call) for call in gh_stub.calls)


def plan_pulls(ticket_dir: Path) -> list[str]:
    text = (ticket_dir / "plan.md").read_text(encoding="utf-8")
    section = text.split("## Pull requests", 1)[1].split("\n## ", 1)[0]
    return re.findall(r"^- (\S+)$", section, re.MULTILINE)


def test_a_pull_request_found_is_added_to_a_local_tickets_plan_once(
    run_cli, bound, make_ticket, write_config, on_github, gh_stub
):
    directory = make_ticket("acme", "billing-app", "local", "cache-ledger")
    write_config(
        "acme/billing-app/local/cache-ledger/ticket.json",
        {"source": "local", "id": "cache-ledger"},
    )
    write_plan(directory, ("billing-app", BRANCH, on_github.path))
    gh_stub.respond(f"pr list acme/billing-app {BRANCH}", [pull()])

    first = run_cli("sync", "local:cache-ledger")
    second = run_cli("sync", "local:cache-ledger")

    assert first.code == 0, first.err
    assert first.json["pulls"]["changed"] is True
    assert plan_pulls(directory) == [PULL]
    assert "None yet." not in (directory / "plan.md").read_text(encoding="utf-8")
    assert second.json["pulls"]["changed"] is False
    assert second.json["changed"] is False


def test_a_pull_request_found_for_a_ticket_with_a_plan_comment_is_published_into_it(
    run_cli, bound, stub_issue, gh_stub, sdlc_home
):
    closing = "https://github.com/acme/ledger/pull/5"
    plan = "# Plan\n\n## Pull requests\n\nNone yet.\n\n## Phase 1: Build\n"
    base = "repos/acme/billing-app/issues/1234"
    stub_issue(
        closed_by=[closing],
        comments=[
            {
                "id": 901,
                "node_id": "IC_901",
                "body": f"sdlc-plan\n\n{plan}",
                "user": {"login": "pablo"},
            }
        ],
    )
    assert run_cli("fetch", "github:1234").code == 0
    gh_stub.respond(f"pr view {closing}", pull(5, url=closing))
    published = plan.replace("None yet.\n", f"- {closing}\n")
    gh_stub.respond_writing(
        "PATCH repos/acme/billing-app/issues/comments/901",
        f"{base}/comments",
        {
            "id": 901,
            "node_id": "IC_901",
            "body": f"sdlc-plan\n\n{published}",
            "user": {"login": "pablo"},
        },
    )

    result = run_cli("sync", "github:1234")

    assert result.code == 0, result.err
    assert [call["input"] for call in gh_stub.inputs] == [
        {"body": f"sdlc-plan\n\n{published}"}
    ]
    assert (sdlc_home / GITHUB / "plan.md").read_text(encoding="utf-8") == (
        WARNING + published
    )


def test_a_pull_request_found_for_a_ticket_with_an_unpublished_plan_is_added_locally(
    run_cli, bound, stub_issue, gh_stub, sdlc_home
):
    closing = "https://github.com/acme/ledger/pull/5"
    stub_issue(closed_by=[closing])
    assert run_cli("fetch", "github:1234").code == 0
    (sdlc_home / GITHUB / "plan.md").write_text(
        "# Plan\n\n## Phase 1: Build\n", encoding="utf-8"
    )
    gh_stub.respond(f"pr view {closing}", pull(5, url=closing))

    result = run_cli("sync", "github:1234")

    assert result.code == 0, result.err
    assert gh_stub.inputs == []
    assert plan_pulls(sdlc_home / GITHUB) == [closing]


def test_a_workspace_row_without_a_path_is_found_as_the_ticket_worktree_under_worktree_root(
    run_cli, github_ticket, make_repository, gh_stub, write_config, tmp_path
):
    (tmp_path / "worktrees" / "billing-app").mkdir(parents=True)
    worktree = make_repository(f"worktrees/billing-app/{BRANCH.replace('/', '-')}")
    worktree.git(
        "remote", "set-url", "origin", "https://github.com/acme/billing-app.git"
    )
    write_config(
        "acme/billing-app/product.json",
        {
            "sources": {
                "github": {"repository": "billing-app"},
                "ado": {"project": "billing-app"},
            },
            "worktree_root": str(tmp_path / "worktrees"),
        },
    )
    write_plan(github_ticket, ("billing-app", BRANCH, ""))
    gh_stub.respond(f"pr list acme/billing-app {BRANCH}", [pull()])

    result = run_cli("sync", "github:1234")

    assert result.code == 0, result.err
    assert [line["url"] for line in result.json["pulls"]["lines"]] == [PULL]
    assert result.json["pulls"]["skipped"] == []


def test_a_workspace_row_without_a_path_is_found_by_its_repository_under_the_scan_roots(
    run_cli, github_ticket, make_repository, gh_stub, write_config
):
    clone = make_repository("billing-app")
    clone.git("remote", "set-url", "origin", "https://github.com/acme/billing-app.git")
    write_config(
        "acme/billing-app/product.json",
        {
            "sources": {
                "github": {"repository": "billing-app"},
                "ado": {"project": "billing-app"},
            },
            "scan_roots": [str(clone.path.parent)],
        },
    )
    write_plan(github_ticket, ("billing-app", BRANCH, ""))
    gh_stub.respond(f"pr list acme/billing-app {BRANCH}", [pull()])

    result = run_cli("sync", "github:1234")

    assert result.code == 0, result.err
    assert [line["url"] for line in result.json["pulls"]["lines"]] == [PULL]
    assert result.json["pulls"]["skipped"] == []


def plan_comment(text: str) -> dict:
    return {"id": 901, "body": f"sdlc-plan\n\n{text}", "user": {"login": "pablo"}}


def test_an_unchanged_tickets_plan_md_is_rebuilt_from_the_mirror_under_the_warning(
    run_cli, bound, stub_issue, gh_stub, sdlc_home
):
    stub_issue(comments=[plan_comment("# Plan\n")])
    assert run_cli("fetch", "github:1234").code == 0
    (sdlc_home / GITHUB / "plan.md").write_bytes(b"# Plan\n")

    result = run_cli("sync", "github:1234")

    assert result.code == 0, result.err
    assert result.json["upstream"]["refreshed"] is False
    assert (sdlc_home / GITHUB / "plan.md").read_bytes() == (
        WARNING + "# Plan\n"
    ).encode("utf-8")


EDITED = (WARNING + "# Plan\n\nA note typed into the copy.\n").encode("utf-8")


def test_sync_keeps_a_hand_edited_copy_of_an_unchanged_ticket_and_says_so(
    run_cli, bound, stub_issue, sdlc_home
):
    stub_issue(comments=[plan_comment("# Plan\n")])
    assert run_cli("fetch", "github:1234").code == 0
    (sdlc_home / GITHUB / "plan.md").write_bytes(EDITED)

    result = run_cli("sync", "github:1234")

    assert result.code == 0, result.err
    assert result.json["plan"] == "edited_locally"
    assert (sdlc_home / GITHUB / "plan.md").read_bytes() == EDITED


def test_sync_keeps_a_hand_edited_copy_when_the_plan_changed_upstream(
    run_cli, bound, stub_issue, sdlc_home
):
    stub_issue(comments=[plan_comment("# Plan\n")])
    assert run_cli("fetch", "github:1234").code == 0
    (sdlc_home / GITHUB / "plan.md").write_bytes(EDITED)
    stub_issue(comments=[plan_comment("# Plan\n\nEdited on the issue.\n")])

    result = run_cli("sync", "github:1234")

    assert result.code == 0, result.err
    assert result.json["upstream"]["refreshed"] is True
    assert result.json["plan"] == "edited_locally"
    assert (sdlc_home / GITHUB / "plan.md").read_bytes() == EDITED


def test_sync_reports_an_untouched_copy_as_mirrored(run_cli, bound, stub_issue):
    stub_issue(comments=[plan_comment("# Plan\n")])
    assert run_cli("fetch", "github:1234").code == 0

    result = run_cli("sync", "github:1234")

    assert result.code == 0, result.err
    assert result.json["plan"] == "mirrored"


def test_a_pull_request_goes_into_the_plan_comment_without_a_hand_edit_of_the_copy(
    run_cli, bound, stub_issue, gh_stub, sdlc_home
):
    closing = "https://github.com/acme/ledger/pull/5"
    plan = "# Plan\n\n## Pull requests\n\nNone yet.\n\n## Phase 1: Build\n"
    stub_issue(
        closed_by=[closing],
        comments=[{**plan_comment(plan), "node_id": "IC_901"}],
    )
    assert run_cli("fetch", "github:1234").code == 0
    edited = (WARNING + plan + "\nA note typed into the copy.\n").encode("utf-8")
    (sdlc_home / GITHUB / "plan.md").write_bytes(edited)
    gh_stub.respond(f"pr view {closing}", pull(5, url=closing))
    published = plan.replace("None yet.\n", f"- {closing}\n")
    gh_stub.respond_writing(
        "PATCH repos/acme/billing-app/issues/comments/901",
        "repos/acme/billing-app/issues/1234/comments",
        {**plan_comment(published), "node_id": "IC_901"},
    )

    result = run_cli("sync", "github:1234")

    assert result.code == 0, result.err
    assert [call["input"] for call in gh_stub.inputs] == [
        {"body": f"sdlc-plan\n\n{published}"}
    ]
    assert (sdlc_home / GITHUB / "plan.md").read_bytes() == edited


def test_sync_leaves_a_local_tickets_plan_byte_for_byte(
    run_cli, bound, make_ticket, write_config
):
    directory = make_ticket("acme", "billing-app", "local", "cache-ledger")
    write_config(
        "acme/billing-app/local/cache-ledger/ticket.json",
        {"source": "local", "id": "cache-ledger"},
    )
    (directory / "plan.md").write_bytes(b"# Plan\r\n\r\nEdited in place.\r\n")

    result = run_cli("sync", "local:cache-ledger")

    assert result.code == 0, result.err
    assert result.json["plan"] == "none"
    assert (directory / "plan.md").read_bytes() == b"# Plan\r\n\r\nEdited in place.\r\n"


def test_sync_leaves_an_unpublished_remote_plan_without_a_warning(
    run_cli, bound, stub_issue, sdlc_home
):
    stub_issue()
    assert run_cli("fetch", "github:1234").code == 0
    (sdlc_home / GITHUB / "plan.md").write_bytes(b"# A plan not yet published\n")

    result = run_cli("sync", "github:1234")

    assert result.code == 0, result.err
    assert result.json["plan"] == "none"
    assert (
        sdlc_home / GITHUB / "plan.md"
    ).read_bytes() == b"# A plan not yet published\n"


def test_a_deleted_mirror_comes_back_even_when_upstream_is_unreachable(
    run_cli, bound, stub_issue, gh_stub, sdlc_home
):
    stub_issue(comments=[plan_comment("# Plan\n")])
    assert run_cli("fetch", "github:1234").code == 0
    (sdlc_home / GITHUB / "plan.md").unlink()
    gh_stub.fail("repos/acme/billing-app/issues/1234", "could not resolve host")

    result = run_cli("sync", "github:1234")

    assert result.code != 0
    assert (sdlc_home / GITHUB / "plan.md").read_bytes() == (
        WARNING + "# Plan\n"
    ).encode("utf-8")


def test_a_closed_issue_with_no_pull_request_is_delivered(run_cli, bound, stub_issue):
    stub_issue(issue={"state": "closed"})
    assert run_cli("fetch", "github:1234").code == 0

    result = run_cli("sync", "github:1234")

    assert result.code == 0, result.err
    assert result.json["delivered"] is True


def test_an_open_issue_is_not_delivered(run_cli, github_ticket):
    result = run_cli("sync", "github:1234")

    assert result.code == 0, result.err
    assert result.json["delivered"] is False
    assert result.json["delivered_reason"] == "github:1234 is open upstream"


@pytest.fixture
def closed_ticket(run_cli, bound, stub_issue, sdlc_home) -> Path:
    stub_issue(issue={"state": "closed"})
    assert run_cli("fetch", "github:1234").code == 0
    return sdlc_home / GITHUB


@pytest.mark.parametrize(
    ("parts", "verdict", "reason"),
    [
        ({}, False, "acme/billing-app#12 is still open"),
        ({"isDraft": True}, False, "acme/billing-app#12 is still draft"),
        (
            {"state": "MERGED"},
            True,
            "github:1234 is closed upstream and no pull request is open",
        ),
        (
            {"state": "CLOSED"},
            True,
            "github:1234 is closed upstream and no pull request is open",
        ),
    ],
)
def test_a_closed_issue_is_delivered_only_once_no_pull_request_is_open(
    run_cli, closed_ticket, gh_stub, parts, verdict, reason
):
    write_plan(closed_ticket, pulls=(PULL,))
    gh_stub.respond(f"pr view {PULL}", pull(**parts))

    result = run_cli("sync", "github:1234")

    assert result.code == 0, result.err
    assert result.json["delivered"] is verdict
    assert result.json["delivered_reason"] == reason


def test_a_pull_request_on_no_known_host_keeps_a_closed_issue_undelivered(
    run_cli, closed_ticket
):
    elsewhere = "https://example.test/pulls/7"
    write_plan(closed_ticket, pulls=(elsewhere,))

    result = run_cli("sync", "github:1234")

    assert result.code == 0, result.err
    assert result.json["delivered"] is False
    assert elsewhere in result.json["delivered_reason"]


STATES = (
    "https://dev.azure.com/acme/billing-app/_apis/wit/workitemtypes/User%20Story/states"
)


@pytest.mark.parametrize(
    ("state", "verdict"),
    [("Closed", True), ("Removed", True), ("Active", False)],
)
def test_a_work_item_is_delivered_when_its_states_category_is_final(
    run_cli, bound, stub_work_item, az_stub, state, verdict
):
    stub_work_item(fields={"System.State": state})
    assert run_cli("fetch", "ado:1234").code == 0
    probe(az_stub, 7)
    az_stub.respond(
        STATES,
        {
            "value": [
                {"name": "Active", "category": "InProgress"},
                {"name": "Closed", "category": "Completed"},
                {"name": "Removed", "category": "Removed"},
            ]
        },
    )

    result = run_cli("sync", "ado:1234")

    assert result.code == 0, result.err
    assert result.json["delivered"] is verdict


def test_a_local_ticket_is_never_delivered(run_cli, bound, make_ticket):
    make_ticket("acme", "billing-app", "local", "cache-ledger")

    result = run_cli("sync", "local:cache-ledger")

    assert result.code == 0, result.err
    assert result.json["delivered"] is False
