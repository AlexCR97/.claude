"""`fetch` mirrors a remote ticket's plan: its `sdlc-plan` comment becomes `plan.md`."""

from pathlib import Path

import pytest

GITHUB = "acme/billing-app/github/1234"
ADO = "acme/billing-app/ado/1234"
ADO_BOTH = ["--coordinate", "organization=acme", "--coordinate", "project=billing-app"]
ITEM = "https://dev.azure.com/acme/_apis/wit/workItems/1234"

PLAN = (
    "# Implementation Plan - github:1234\n\n## Phase 1: Cache\n\n**Status:** Pending\n"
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


def github_comment(number: int, body: str) -> dict:
    return {"id": number, "body": body, "user": {"login": "pablo"}}


def plan_of(sdlc_home: Path, ticket: str) -> bytes | None:
    path = sdlc_home / ticket / "plan.md"
    return path.read_bytes() if path.is_file() else None


def test_a_github_plan_comment_becomes_plan_md_byte_for_byte(
    run_cli, bound, stub_issue, sdlc_home
):
    stub_issue(
        comments=[
            github_comment(7, "A human's question."),
            github_comment(901, f"sdlc-plan\n\n{PLAN}"),
        ]
    )

    result = run_cli("fetch", "github:1234")

    assert result.code == 0, result.err
    assert plan_of(sdlc_home, GITHUB) == PLAN.encode("utf-8")


def test_a_ticket_with_no_plan_comment_keeps_its_unpublished_local_plan(
    run_cli, bound, stub_issue, sdlc_home
):
    stub_issue()
    assert run_cli("fetch", "github:1234").code == 0
    (sdlc_home / GITHUB / "plan.md").write_bytes(b"# A plan not yet published\r\n")

    result = run_cli("fetch", "github:1234")

    assert result.code == 0, result.err
    assert plan_of(sdlc_home, GITHUB) == b"# A plan not yet published\r\n"


def test_a_ticket_with_no_plan_comment_and_no_plan_gets_none(
    run_cli, bound, stub_issue, sdlc_home
):
    stub_issue(comments=[github_comment(7, "A human's question.")])

    result = run_cli("fetch", "github:1234")

    assert result.code == 0, result.err
    assert plan_of(sdlc_home, GITHUB) is None


def test_an_azure_devops_plan_comment_becomes_plan_md(
    run_cli, bound, stub_work_item, az_stub, sdlc_home
):
    stub_work_item(
        comments=[
            {
                "id": 501,
                "text": f"sdlc-plan\n\n{PLAN}",
                "format": "markdown",
                "createdBy": {"displayName": "Pablo"},
            },
        ]
    )

    result = run_cli("fetch", "ado:1234", *ADO_BOTH)

    assert result.code == 0, result.err
    assert plan_of(sdlc_home, ADO) == PLAN.encode("utf-8")
