"""`plan publish` and `journal post` write a remote ticket's plan and journal upstream, then read them back."""

import json
from pathlib import Path

import pytest

GITHUB = "acme/billing-app/github/1234"
BASE = "repos/acme/billing-app/issues/1234"

PLAN = "# Implementation Plan - github:1234\n\n## Phase 1: Cache\n\n### Step 1.1\n\n**Status:** Pending\n"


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


@pytest.fixture
def body_file(tmp_path: Path):
    def write(text: str, name: str = "body.md") -> Path:
        path = tmp_path / name
        path.write_text(text, encoding="utf-8")
        return path

    return write


def comment(number: int, body: str) -> dict:
    return {
        "id": number,
        "node_id": f"IC_{number}",
        "body": body,
        "user": {"login": "pablo"},
    }


def raw_comments(sdlc_home: Path) -> list[dict]:
    raw = json.loads(
        (sdlc_home / GITHUB / "raw" / "raw.json").read_text(encoding="utf-8")
    )
    return raw["comments"]


def test_publishing_a_plan_on_a_ticket_without_one_posts_a_marked_comment_and_reads_it_back(
    run_cli, bound, stub_issue, gh_stub, body_file, sdlc_home
):
    stub_issue()
    assert run_cli("fetch", "github:1234").code == 0
    gh_stub.respond_writing(
        f"POST {BASE}/comments",
        f"{BASE}/comments",
        comment(901, f"sdlc-plan\n\n{PLAN}"),
    )

    result = run_cli(
        "plan", "publish", "github:1234", "--body-file", str(body_file(PLAN))
    )

    assert result.code == 0, result.err
    sent = [call for call in gh_stub.inputs if "POST" in call["args"]]
    assert [call["input"] for call in sent] == [{"body": f"sdlc-plan\n\n{PLAN}"}]
    assert [c["id"] for c in raw_comments(sdlc_home)] == [901]


def test_publishing_a_plan_again_edits_the_plan_comment_in_place(
    run_cli, bound, stub_issue, gh_stub, body_file, sdlc_home
):
    stub_issue(
        comments=[
            comment(7, "A human's question."),
            comment(901, "sdlc-plan\n\nold plan\n"),
        ]
    )
    assert run_cli("fetch", "github:1234").code == 0
    gh_stub.respond_writing(
        "PATCH repos/acme/billing-app/issues/comments/901",
        f"{BASE}/comments",
        comment(901, f"sdlc-plan\n\n{PLAN}"),
    )

    result = run_cli(
        "plan", "publish", "github:1234", "--body-file", str(body_file(PLAN))
    )

    assert result.code == 0, result.err
    assert [(call["args"][1], call["args"][3]) for call in gh_stub.inputs] == [
        ("repos/acme/billing-app/issues/comments/901", "PATCH")
    ]
    assert [(c["id"], c["body"]) for c in raw_comments(sdlc_home)] == [
        (7, "A human's question."),
        (901, f"sdlc-plan\n\n{PLAN}"),
    ]


def test_a_new_plan_comment_on_github_is_pinned(
    run_cli, bound, stub_issue, gh_stub, body_file
):
    stub_issue()
    assert run_cli("fetch", "github:1234").code == 0
    gh_stub.respond_writing(
        f"POST {BASE}/comments",
        f"{BASE}/comments",
        comment(901, f"sdlc-plan\n\n{PLAN}"),
    )
    gh_stub.respond(
        "graphql", {"data": {"pinIssueComment": {"issueComment": {"isPinned": True}}}}
    )

    result = run_cli(
        "plan", "publish", "github:1234", "--body-file", str(body_file(PLAN))
    )

    assert result.code == 0, result.err
    pins = [call for call in gh_stub.calls if call[:2] == ["api", "graphql"]]
    assert len(pins) == 1
    assert "pinIssueComment" in " ".join(pins[0]) and "id=IC_901" in pins[0]
    assert result.json["comment"]["pinned"] is True


def test_a_plan_comment_that_cannot_be_pinned_is_still_published(
    run_cli, bound, stub_issue, gh_stub, body_file
):
    stub_issue()
    assert run_cli("fetch", "github:1234").code == 0
    gh_stub.respond_writing(
        f"POST {BASE}/comments",
        f"{BASE}/comments",
        comment(901, f"sdlc-plan\n\n{PLAN}"),
    )
    gh_stub.fail("graphql", "gh: Resource not accessible by integration")

    result = run_cli(
        "plan", "publish", "github:1234", "--body-file", str(body_file(PLAN))
    )

    assert result.code == 0, result.err
    assert result.json["comment"]["pinned"] is False
    assert "Resource not accessible" in result.json["comment"]["pin_error"]


ENTRY = "# Journal entry - 2026-12-16 10:00 UTC\n\n**Next:** write the cache test\n"
POSTED_ENTRY = f"sdlc-journal-entry `2026-12-16T10-00-00Z.md`\n\n{ENTRY}"


def test_a_journal_entry_on_a_ticket_without_a_plan_posts_a_placeholder_plan_first(
    run_cli, bound, stub_issue, gh_stub, body_file, sdlc_home
):
    stub_issue()
    assert run_cli("fetch", "github:1234").code == 0
    gh_stub.respond_writing_in_turn(
        f"POST {BASE}/comments",
        f"{BASE}/comments",
        comment(901, "sdlc-plan\n\nNo plan yet.\n"),
        comment(902, POSTED_ENTRY),
    )
    gh_stub.respond(
        "graphql", {"data": {"pinIssueComment": {"issueComment": {"isPinned": True}}}}
    )

    result = run_cli(
        "journal", "post", "github:1234", "--body-file", str(body_file(POSTED_ENTRY))
    )

    assert result.code == 0, result.err
    assert [call["input"]["body"] for call in gh_stub.inputs] == [
        "sdlc-plan\n\nNo plan yet.\n",
        POSTED_ENTRY,
    ]
    journal = sdlc_home / GITHUB / "journal" / "2026-12-16T10-00-00Z.md"
    assert journal.read_text(encoding="utf-8") == ENTRY


def test_a_plan_is_not_published_over_a_ticket_that_changed_upstream(
    run_cli, bound, stub_issue, gh_stub, body_file
):
    stub_issue()
    assert run_cli("fetch", "github:1234").code == 0
    stub_issue(issue={"title": "Cache the ledger lookup, and the balance"})
    gh_stub.respond_writing(
        f"POST {BASE}/comments",
        f"{BASE}/comments",
        comment(901, f"sdlc-plan\n\n{PLAN}"),
    )

    result = run_cli(
        "plan", "publish", "github:1234", "--body-file", str(body_file(PLAN))
    )

    assert result.code == 1
    assert "changed upstream" in result.err
    assert gh_stub.inputs == []


def test_a_failed_post_exits_with_the_error_and_leaves_the_mirror_as_it_was(
    run_cli, bound, stub_issue, gh_stub, body_file, sdlc_home
):
    stub_issue()
    assert run_cli("fetch", "github:1234").code == 0
    gh_stub.fail(f"POST {BASE}/comments", "gh: Something went wrong (HTTP 502)")

    result = run_cli(
        "plan", "publish", "github:1234", "--body-file", str(body_file(PLAN))
    )

    assert result.code == 1
    assert "HTTP 502" in result.err
    assert raw_comments(sdlc_home) == []


def test_a_plan_over_githubs_comment_limit_is_refused_before_any_write(
    run_cli, bound, stub_issue, gh_stub, body_file
):
    stub_issue()
    assert run_cli("fetch", "github:1234").code == 0
    too_long = "é" * (65536 - len("sdlc-plan\n\n") + 1)

    result = run_cli(
        "plan", "publish", "github:1234", "--body-file", str(body_file(too_long))
    )

    assert result.code == 1
    assert "65536" in result.err
    assert gh_stub.inputs == []


ITEM = "https://dev.azure.com/acme/_apis/wit/workItems/1234"
COMMENTS = "https://dev.azure.com/acme/billing-app/_apis/wit/workItems/1234/comments"
ADO_BOTH = ["--coordinate", "organization=acme", "--coordinate", "project=billing-app"]


def method_and_url(call: dict) -> tuple[str, str]:
    args = call["args"]
    return args[args.index("--method") + 1], args[args.index("--url") + 1]


def test_publishing_a_plan_on_azure_devops_posts_a_markdown_comment_then_edits_it_in_place(
    run_cli, bound, stub_work_item, az_stub, body_file
):
    stub_work_item()
    az_stub.respond(f"{ITEM}?fields=System.Rev", {"rev": 7})
    assert run_cli("fetch", "ado:1234", *ADO_BOTH).code == 0
    az_stub.respond(f"{COMMENTS}?format=markdown", {"id": 501, "version": 1})

    created = run_cli(
        "plan", "publish", "ado:1234", "--body-file", str(body_file(PLAN))
    )

    assert created.code == 0, created.err
    assert [method_and_url(call) for call in az_stub.inputs] == [("post", COMMENTS)]
    assert az_stub.inputs[0]["input"] == {"text": f"sdlc-plan\n\n{PLAN}"}
    assert "format=markdown" in az_stub.inputs[0]["args"]
    assert "pinned" not in created.json["comment"]


def test_publishing_a_plan_again_on_azure_devops_edits_its_comment(
    run_cli, bound, stub_work_item, az_stub, body_file
):
    stub_work_item(
        comments=[
            {
                "id": 501,
                "text": "sdlc-plan\n\nold plan\n",
                "format": "markdown",
                "createdBy": {"displayName": "Pablo"},
            },
        ]
    )
    az_stub.respond(f"{ITEM}?fields=System.Rev", {"rev": 7})
    assert run_cli("fetch", "ado:1234", *ADO_BOTH).code == 0
    az_stub.respond(f"{COMMENTS}/501?format=markdown", {"id": 501, "version": 2})

    result = run_cli("plan", "publish", "ado:1234", "--body-file", str(body_file(PLAN)))

    assert result.code == 0, result.err
    assert [method_and_url(call) for call in az_stub.inputs] == [
        ("patch", f"{COMMENTS}/501")
    ]
    assert az_stub.inputs[0]["input"] == {"text": f"sdlc-plan\n\n{PLAN}"}


def test_a_journal_entry_on_a_ticket_with_an_unpublished_local_plan_publishes_that_plan(
    run_cli, bound, stub_issue, gh_stub, body_file, sdlc_home
):
    stub_issue()
    assert run_cli("fetch", "github:1234").code == 0
    (sdlc_home / GITHUB / "plan.md").write_text(PLAN, encoding="utf-8")
    gh_stub.respond_writing_in_turn(
        f"POST {BASE}/comments",
        f"{BASE}/comments",
        comment(901, f"sdlc-plan\n\n{PLAN}"),
        comment(902, POSTED_ENTRY),
    )
    gh_stub.respond(
        "graphql", {"data": {"pinIssueComment": {"issueComment": {"isPinned": True}}}}
    )

    result = run_cli(
        "journal", "post", "github:1234", "--body-file", str(body_file(POSTED_ENTRY))
    )

    assert result.code == 0, result.err
    assert [call["input"]["body"] for call in gh_stub.inputs] == [
        f"sdlc-plan\n\n{PLAN}",
        POSTED_ENTRY,
    ]


def test_a_plan_is_not_published_over_a_plan_edited_elsewhere(
    run_cli, bound, stub_issue, gh_stub, body_file
):
    stub_issue(comments=[comment(901, "sdlc-plan\n\nold plan\n")])
    assert run_cli("fetch", "github:1234").code == 0
    stub_issue(comments=[comment(901, "sdlc-plan\n\nanother machine's plan\n")])

    result = run_cli(
        "plan", "publish", "github:1234", "--body-file", str(body_file(PLAN))
    )

    assert result.code == 1
    assert "plan_changed" in result.err
    assert gh_stub.inputs == []


def test_a_plan_can_be_published_right_after_a_journal_post_opened_the_plan_comment(
    run_cli, bound, stub_issue, gh_stub, body_file
):
    stub_issue()
    assert run_cli("fetch", "github:1234").code == 0
    gh_stub.respond_writing_in_turn(
        f"POST {BASE}/comments",
        f"{BASE}/comments",
        comment(901, "sdlc-plan\n\nNo plan yet.\n"),
        comment(902, POSTED_ENTRY),
    )
    gh_stub.respond(
        "graphql", {"data": {"pinIssueComment": {"issueComment": {"isPinned": True}}}}
    )
    assert (
        run_cli(
            "journal",
            "post",
            "github:1234",
            "--body-file",
            str(body_file(POSTED_ENTRY)),
        ).code
        == 0
    )
    gh_stub.respond_writing(
        "PATCH repos/acme/billing-app/issues/comments/901",
        f"{BASE}/comments",
        comment(901, f"sdlc-plan\n\n{PLAN}"),
    )

    result = run_cli(
        "plan", "publish", "github:1234", "--body-file", str(body_file(PLAN))
    )

    assert result.code == 0, result.err
    assert result.json["comment"] == {"id": 901, "action": "edited"}


OLD_PLAN = """# Implementation Plan - github:1234

## Workspace

### Scan roots

- `C:/src` - default scan root

### Worktrees

| Repository  | Branch       | Kind   | Path              |
| ----------- | ------------ | ------ | ----------------- |
| billing-app | feat/1234-ok | linked | `C:/src/b-1234`   |

### Plain directories

| Plain directory | Path       |
| --------------- | ---------- |
| notes           | `C:/notes` |

## Phase 1: Cache

### Step 1.1

**Status:** Pending
"""

PUBLISHED_OLD_PLAN = """# Implementation Plan - github:1234

## Workspace

### Worktrees

| Repository | Branch | Kind |
| --- | --- | --- |
| billing-app | feat/1234-ok | linked |

## Pull requests

- https://github.com/acme/billing-app/pull/12

## Phase 1: Cache

### Step 1.1

**Status:** Pending
"""

OLD_PULLS = "# Pull requests\n\n- [acme/billing-app#12](https://github.com/acme/billing-app/pull/12) - open\n"


def test_an_old_local_plan_goes_up_without_this_machines_paths_and_with_its_pull_requests(
    run_cli, bound, stub_issue, gh_stub, body_file, sdlc_home
):
    stub_issue()
    assert run_cli("fetch", "github:1234").code == 0
    (sdlc_home / GITHUB / "plan.md").write_text(OLD_PLAN, encoding="utf-8")
    (sdlc_home / GITHUB / "pulls.md").write_text(OLD_PULLS, encoding="utf-8")
    gh_stub.respond_writing_in_turn(
        f"POST {BASE}/comments",
        f"{BASE}/comments",
        comment(901, f"sdlc-plan\n\n{PUBLISHED_OLD_PLAN}"),
        comment(902, POSTED_ENTRY),
    )
    gh_stub.respond(
        "graphql", {"data": {"pinIssueComment": {"issueComment": {"isPinned": True}}}}
    )

    result = run_cli(
        "journal", "post", "github:1234", "--body-file", str(body_file(POSTED_ENTRY))
    )

    assert result.code == 0, result.err
    assert gh_stub.inputs[0]["input"]["body"] == f"sdlc-plan\n\n{PUBLISHED_OLD_PLAN}"
    assert not (sdlc_home / GITHUB / "pulls.md").exists()


def test_a_published_plan_never_carries_this_machines_paths(
    run_cli, bound, stub_issue, gh_stub, body_file
):
    stub_issue()
    assert run_cli("fetch", "github:1234").code == 0
    gh_stub.respond_writing(
        f"POST {BASE}/comments",
        f"{BASE}/comments",
        comment(901, "sdlc-plan\n\nx"),
    )
    gh_stub.respond(
        "graphql", {"data": {"pinIssueComment": {"issueComment": {"isPinned": True}}}}
    )

    result = run_cli(
        "plan", "publish", "github:1234", "--body-file", str(body_file(OLD_PLAN))
    )

    assert result.code == 0, result.err
    body = gh_stub.inputs[0]["input"]["body"]
    assert "C:/" not in body and "### Scan roots" not in body
    assert "| billing-app | feat/1234-ok | linked |" in body


def test_a_journal_entry_on_an_azure_devops_item_without_a_plan_posts_a_placeholder_plan_first(
    run_cli, bound, stub_work_item, az_stub, body_file
):
    stub_work_item()
    az_stub.respond(f"{ITEM}?fields=System.Rev", {"rev": 7})
    assert run_cli("fetch", "ado:1234", *ADO_BOTH).code == 0
    az_stub.respond(f"{COMMENTS}?format=markdown", {"id": 501, "version": 1})

    result = run_cli(
        "journal", "post", "ado:1234", "--body-file", str(body_file(POSTED_ENTRY))
    )

    assert result.code == 0, result.err
    assert [method_and_url(call) for call in az_stub.inputs] == [
        ("post", COMMENTS),
        ("post", COMMENTS),
    ]
    assert [call["input"]["text"] for call in az_stub.inputs] == [
        "sdlc-plan\n\nNo plan yet.\n",
        POSTED_ENTRY,
    ]


PROSE_PLAN = """# Implementation Plan - github:1234

## Workspace

The main worktree (`main`, `C:\\Users\\pablo\\src\\billing-app`) is protected, so the work moved to `C:\\Users\\Pablo Castillo\\wt\\b-1234`.

## Phase 1: Cache

Recorded in [ADR 0002](file:///C:/Users/pablo/src/billing-app/docs/adr/0002-cache.md); see https://github.com/acme/billing-app and D:/logs/run.txt too.

### Step 1.1

**Status:** Pending
"""

REDACTED_PROSE_PLAN = """# Implementation Plan - github:1234

## Workspace

The main worktree (`main`, `billing-app`) is protected, so the work moved to `b-1234`.

## Phase 1: Cache

Recorded in ADR 0002; see https://github.com/acme/billing-app and run.txt too.

### Step 1.1

**Status:** Pending
"""


def test_a_path_anywhere_in_a_published_plan_is_cut_to_its_last_segment(
    run_cli, bound, stub_issue, gh_stub, body_file
):
    stub_issue()
    assert run_cli("fetch", "github:1234").code == 0
    gh_stub.respond_writing(
        f"POST {BASE}/comments", f"{BASE}/comments", comment(901, "sdlc-plan\n\nx")
    )
    gh_stub.respond(
        "graphql", {"data": {"pinIssueComment": {"issueComment": {"isPinned": True}}}}
    )

    result = run_cli(
        "plan", "publish", "github:1234", "--body-file", str(body_file(PROSE_PLAN))
    )

    assert result.code == 0, result.err
    assert gh_stub.inputs[0]["input"]["body"] == f"sdlc-plan\n\n{REDACTED_PROSE_PLAN}"


WARNING = (
    "> [!WARNING]\n"
    "> Local copy of this ticket's plan comment: https://github.com/acme/billing-app/issues/1234."
    " Do not edit it: `fetch` overwrites this file.\n"
    "> Change the plan with `/sdlc:plan`, or with `plan publish`.\n"
    "\n"
)


def test_a_plan_published_from_its_local_copy_edits_the_comment_without_the_warning(
    run_cli, bound, stub_issue, gh_stub, body_file
):
    stub_issue(comments=[comment(901, "sdlc-plan\n\nold plan\n")])
    assert run_cli("fetch", "github:1234").code == 0
    gh_stub.respond_writing(
        "PATCH repos/acme/billing-app/issues/comments/901",
        f"{BASE}/comments",
        comment(901, f"sdlc-plan\n\n{PLAN}"),
    )

    result = run_cli(
        "plan", "publish", "github:1234", "--body-file", str(body_file(WARNING + PLAN))
    )

    assert result.code == 0, result.err
    assert [call["input"] for call in gh_stub.inputs] == [
        {"body": f"sdlc-plan\n\n{PLAN}"}
    ]


def test_a_first_plan_comment_posted_from_a_warned_body_holds_no_warning(
    run_cli, bound, stub_issue, gh_stub, body_file
):
    stub_issue()
    assert run_cli("fetch", "github:1234").code == 0
    gh_stub.respond_writing(
        f"POST {BASE}/comments",
        f"{BASE}/comments",
        comment(901, f"sdlc-plan\n\n{PLAN}"),
    )

    result = run_cli(
        "plan", "publish", "github:1234", "--body-file", str(body_file(WARNING + PLAN))
    )

    assert result.code == 0, result.err
    sent = [call for call in gh_stub.inputs if "POST" in call["args"]]
    assert [call["input"] for call in sent] == [{"body": f"sdlc-plan\n\n{PLAN}"}]


@pytest.mark.parametrize(
    ("body", "sent"),
    [
        (
            "> [!WARNING]\n> Local copy of the plan, in an older wording.\n"
            "> Edit it upstream.\n\n" + PLAN,
            PLAN,
        ),
        (
            "> [!WARNING]\n> Rotate the key before phase 2.\n\n" + PLAN,
            "> [!WARNING]\n> Rotate the key before phase 2.\n\n" + PLAN,
        ),
    ],
    ids=["an older wording of the warning", "a plan's own alert"],
)
def test_only_the_copys_warning_is_kept_out_of_the_plan_comment(
    run_cli, bound, stub_issue, gh_stub, body_file, body, sent
):
    stub_issue(comments=[comment(901, "sdlc-plan\n\nold plan\n")])
    assert run_cli("fetch", "github:1234").code == 0
    gh_stub.respond_writing(
        "PATCH repos/acme/billing-app/issues/comments/901",
        f"{BASE}/comments",
        comment(901, f"sdlc-plan\n\n{sent}"),
    )

    result = run_cli(
        "plan", "publish", "github:1234", "--body-file", str(body_file(body))
    )

    assert result.code == 0, result.err
    assert [call["input"] for call in gh_stub.inputs] == [
        {"body": f"sdlc-plan\n\n{sent}"}
    ]


def test_a_journal_entry_opening_the_plan_comment_from_a_warned_plan_md_sends_no_warning(
    run_cli, bound, stub_issue, gh_stub, body_file, sdlc_home
):
    stub_issue()
    assert run_cli("fetch", "github:1234").code == 0
    (sdlc_home / GITHUB / "plan.md").write_text(WARNING + PLAN, encoding="utf-8")
    gh_stub.respond_writing_in_turn(
        f"POST {BASE}/comments",
        f"{BASE}/comments",
        comment(901, f"sdlc-plan\n\n{PLAN}"),
        comment(902, POSTED_ENTRY),
    )
    gh_stub.respond(
        "graphql", {"data": {"pinIssueComment": {"issueComment": {"isPinned": True}}}}
    )

    result = run_cli(
        "journal", "post", "github:1234", "--body-file", str(body_file(POSTED_ENTRY))
    )

    assert result.code == 0, result.err
    assert gh_stub.inputs[0]["input"]["body"] == f"sdlc-plan\n\n{PLAN}"


def test_a_hand_edit_once_published_is_overwritten_by_its_own_copy(
    run_cli, bound, stub_issue, gh_stub, sdlc_home
):
    stub_issue(comments=[comment(901, f"sdlc-plan\n\n{PLAN}")])
    assert run_cli("fetch", "github:1234").code == 0
    copy = sdlc_home / GITHUB / "plan.md"
    copy.write_bytes(
        (WARNING + PLAN + "\nNotes in C:\\Users\\pablo\\notes.md\n").encode("utf-8")
    )
    published = PLAN + "\nNotes in notes.md\n"
    gh_stub.respond_writing(
        "PATCH repos/acme/billing-app/issues/comments/901",
        f"{BASE}/comments",
        comment(901, f"sdlc-plan\n\n{published}"),
    )

    result = run_cli("plan", "publish", "github:1234", "--body-file", str(copy))

    assert result.code == 0, result.err
    assert gh_stub.inputs[0]["input"] == {"body": f"sdlc-plan\n\n{published}"}
    assert result.json["fetched"]["plan"] == "mirrored"
    assert copy.read_bytes() == (WARNING + published).encode("utf-8")


def test_a_refused_push_of_a_hand_edit_leaves_the_copy_as_it_was(
    run_cli, bound, stub_issue, gh_stub, sdlc_home
):
    stub_issue(comments=[comment(901, f"sdlc-plan\n\n{PLAN}")])
    assert run_cli("fetch", "github:1234").code == 0
    copy = sdlc_home / GITHUB / "plan.md"
    edited = (WARNING + PLAN + "\nA note typed into the copy.\n").encode("utf-8")
    copy.write_bytes(edited)
    stub_issue(comments=[comment(901, "sdlc-plan\n\nanother machine's plan\n")])

    result = run_cli("plan", "publish", "github:1234", "--body-file", str(copy))

    assert result.code == 1
    assert "plan_changed" in result.err
    assert gh_stub.inputs == []
    assert copy.read_bytes() == edited


def test_an_old_local_plan_once_posted_by_a_journal_entry_becomes_the_warned_mirror(
    run_cli, bound, stub_issue, gh_stub, body_file, sdlc_home
):
    stub_issue()
    assert run_cli("fetch", "github:1234").code == 0
    (sdlc_home / GITHUB / "plan.md").write_text(OLD_PLAN, encoding="utf-8")
    (sdlc_home / GITHUB / "pulls.md").write_text(OLD_PULLS, encoding="utf-8")
    gh_stub.respond_writing_in_turn(
        f"POST {BASE}/comments",
        f"{BASE}/comments",
        comment(901, f"sdlc-plan\n\n{PUBLISHED_OLD_PLAN}"),
        comment(902, POSTED_ENTRY),
    )
    gh_stub.respond(
        "graphql", {"data": {"pinIssueComment": {"issueComment": {"isPinned": True}}}}
    )

    result = run_cli(
        "journal", "post", "github:1234", "--body-file", str(body_file(POSTED_ENTRY))
    )

    assert result.code == 0, result.err
    assert (sdlc_home / GITHUB / "plan.md").read_bytes() == (
        WARNING + PUBLISHED_OLD_PLAN
    ).encode("utf-8")


def test_a_published_hand_edit_is_overwritten_though_the_tracker_trimmed_its_whitespace(
    run_cli, bound, stub_issue, gh_stub, sdlc_home
):
    stub_issue(comments=[comment(901, f"sdlc-plan\n\n{PLAN}")])
    assert run_cli("fetch", "github:1234").code == 0
    copy = sdlc_home / GITHUB / "plan.md"
    copy.write_bytes((WARNING + PLAN + "\nA note.   \n\n\n").encode("utf-8"))
    gh_stub.respond_writing(
        "PATCH repos/acme/billing-app/issues/comments/901",
        f"{BASE}/comments",
        comment(901, f"sdlc-plan\n\n{PLAN}\nA note."),
    )

    result = run_cli("plan", "publish", "github:1234", "--body-file", str(copy))

    assert result.code == 0, result.err
    assert result.json["fetched"]["plan"] == "mirrored"
    assert copy.read_bytes() == (WARNING + PLAN + "\nA note.").encode("utf-8")
