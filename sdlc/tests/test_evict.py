"""`evict`: list the delivered remote tickets in a scope, and with `--apply` delete exactly the batch listed."""

import hashlib
from pathlib import Path

import pytest

GITHUB = "acme/billing-app/github/1234"
QUALIFIED = "acme/billing-app/github:1234"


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


def tree_of(directory: Path) -> str:
    """A hash of every file's path and bytes under `directory`."""
    digest = hashlib.sha256()
    for path in sorted(directory.rglob("*")):
        digest.update(path.relative_to(directory).as_posix().encode())
        if path.is_file():
            digest.update(path.read_bytes())
    return digest.hexdigest()


@pytest.fixture
def closed_ticket(run_cli, bound, stub_issue, sdlc_home) -> Path:
    stub_issue(issue={"state": "closed"})
    assert run_cli("fetch", "github:1234").code == 0
    return sdlc_home / GITHUB


def test_a_closed_issue_is_listed_as_delivered_and_nothing_is_written(
    run_cli, closed_ticket, sdlc_home
):
    before = tree_of(sdlc_home)

    result = run_cli("evict")

    assert result.code == 0, result.err
    assert [ticket["ticket"] for ticket in result.json["delivered"]] == [QUALIFIED]
    assert result.json["digest"]
    assert result.json["applied"] is False
    assert tree_of(sdlc_home) == before


def test_apply_removes_the_whole_directory_and_its_emptied_source_directory(
    run_cli, closed_ticket, sdlc_home
):
    (closed_ticket / "artifacts").mkdir()
    (closed_ticket / "artifacts" / "scout.py").write_text("print(1)", encoding="utf-8")
    digest = run_cli("evict").json["digest"]

    result = run_cli("evict", "--apply", "--digest", digest)

    assert result.code == 0, result.err
    assert result.json["applied"] is True
    assert result.json["evicted"] == [QUALIFIED]
    assert not (sdlc_home / "acme" / "billing-app" / "github").exists()
    assert (sdlc_home / "acme" / "billing-app" / "product.json").is_file()
    assert (sdlc_home / "acme" / "namespace.json").is_file()


def test_apply_keeps_a_source_directory_that_still_holds_a_ticket(
    run_cli, closed_ticket, stub_issue, sdlc_home
):
    stub_issue(number=1235)
    assert run_cli("fetch", "github:1235").code == 0
    digest = run_cli("evict").json["digest"]

    result = run_cli("evict", "--apply", "--digest", digest)

    assert result.code == 0, result.err
    assert not closed_ticket.exists()
    assert (sdlc_home / "acme" / "billing-app" / "github" / "1235").is_dir()


PULL = "https://github.com/acme/billing-app/pull/12"


def test_an_open_issue_is_not_listed(run_cli, bound, stub_issue):
    stub_issue()
    assert run_cli("fetch", "github:1234").code == 0

    result = run_cli("evict")

    assert result.code == 0, result.err
    assert result.json["delivered"] == []


def test_a_closed_issue_with_an_open_pull_request_is_not_listed(
    run_cli, closed_ticket, gh_stub
):
    (closed_ticket / "plan.md").write_text(
        f"# Plan\n\n## Pull requests\n\n- {PULL}\n", encoding="utf-8"
    )
    gh_stub.respond(
        f"pr view {PULL}",
        {
            "number": 12,
            "url": PULL,
            "state": "OPEN",
            "isDraft": False,
            "reviewDecision": "",
            "statusCheckRollup": [],
        },
    )

    result = run_cli("evict")

    assert result.code == 0, result.err
    assert result.json["delivered"] == []


def test_a_local_ticket_is_never_listed_even_when_named(
    run_cli, bound, make_ticket, sdlc_home
):
    local = make_ticket("acme", "billing-app", "local", "cache-ledger")
    (local / "ticket.json").write_text('{"source": "local"}', encoding="utf-8")

    named = run_cli("evict", "acme/billing-app/local:cache-ledger")
    whole = run_cli("evict", "--apply", "--digest", run_cli("evict").json["digest"])

    assert named.code == 0, named.err
    assert named.json["delivered"] == []
    assert whole.json["evicted"] == []
    assert local.is_dir()


@pytest.fixture
def two_products(run_cli, closed_ticket, write_config, stub_issue) -> None:
    write_config(
        "acme/ledger/product.json", {"sources": {"github": {"repository": "ledger"}}}
    )
    stub_issue(repository="ledger", number=7, issue={"state": "closed"})
    assert (
        run_cli(
            "fetch",
            "github:7",
            "--coordinate",
            "owner=acme",
            "--coordinate",
            "repository=ledger",
        ).code
        == 0
    )


@pytest.mark.parametrize(
    ("scope", "listed"),
    [
        ("acme", ["acme/billing-app/github:1234", "acme/ledger/github:7"]),
        ("acme/ledger", ["acme/ledger/github:7"]),
        ("acme/billing-app/github:1234", ["acme/billing-app/github:1234"]),
    ],
)
def test_a_scope_limits_the_listing(run_cli, two_products, scope, listed):
    result = run_cli("evict", scope)

    assert result.code == 0, result.err
    assert sorted(ticket["ticket"] for ticket in result.json["delivered"]) == listed


def test_an_unknown_scope_is_refused_and_writes_nothing(
    run_cli, closed_ticket, sdlc_home
):
    before = tree_of(sdlc_home)

    result = run_cli("evict", "acme/nowhere")

    assert result.code == 1
    assert "is not in the SDLC home" in result.err
    assert tree_of(sdlc_home) == before


def comment(number: int, body: str) -> dict:
    return {"id": number, "body": body, "user": {"login": "pablo"}}


PLAN_COMMENT = comment(901, "sdlc-plan\n\n# Plan\n\n## Pull requests\n\nNone yet.\n")


@pytest.fixture
def hand_edited(run_cli, bound, stub_issue, sdlc_home) -> Path:
    stub_issue(issue={"state": "closed"}, comments=[PLAN_COMMENT])
    assert run_cli("fetch", "github:1234").code == 0
    plan = sdlc_home / GITHUB / "plan.md"
    plan.write_text(
        plan.read_text(encoding="utf-8") + "\n- a note never published\n",
        encoding="utf-8",
    )
    return sdlc_home / GITHUB


def test_a_hand_edited_plan_holds_the_ticket_back_from_the_batch(run_cli, hand_edited):
    listing = run_cli("evict")

    result = run_cli("evict", "--apply", "--digest", listing.json["digest"])

    assert listing.code == 0, listing.err
    assert listing.json["delivered"] == []
    assert [held["ticket"] for held in listing.json["held_back"]] == [QUALIFIED]
    assert "plan.md" in listing.json["held_back"][0]["reason"]
    assert result.json["evicted"] == []
    assert hand_edited.is_dir()


def test_a_held_back_ticket_is_evicted_when_named(run_cli, hand_edited):
    digest = run_cli("evict").json["digest"]

    result = run_cli("evict", "--apply", "--digest", digest, "--include", QUALIFIED)

    assert result.code == 0, result.err
    assert result.json["evicted"] == [QUALIFIED]
    assert not hand_edited.exists()


def test_an_unmirrored_journal_entry_holds_the_ticket_back(
    run_cli, closed_ticket, stub_issue
):
    entry = "sdlc-journal-entry `2026-11-25T10-00-00Z.md`\n\n# Journal entry\n"
    stub_issue(issue={"state": "closed"}, comments=[comment(902, entry)])

    result = run_cli("evict")

    assert result.code == 0, result.err
    assert [held["ticket"] for held in result.json["held_back"]] == [QUALIFIED]
    assert "journal_unmirrored" in result.json["held_back"][0]["reason"]


ISSUE = "repos/acme/billing-app/issues/1234"


@pytest.mark.parametrize(
    "failure",
    ["error connecting to api.github.com", "gh: Bad credentials (HTTP 401)"],
)
def test_a_ticket_whose_upstream_cannot_be_read_is_skipped_and_kept(
    run_cli, closed_ticket, gh_stub, failure
):
    gh_stub.fail(ISSUE, failure)
    digest = run_cli("evict").json["digest"]

    result = run_cli("evict", "--apply", "--digest", digest)

    assert result.code == 0, result.err
    assert [skipped["ticket"] for skipped in result.json["skipped"]] == [QUALIFIED]
    assert result.json["evicted"] == []
    assert closed_ticket.is_dir()


def test_a_ticket_gone_upstream_is_listed_as_gone_and_evicted(
    run_cli, closed_ticket, gh_stub
):
    gh_stub.fail(ISSUE, "gh: Not Found (HTTP 404)")
    listing = run_cli("evict")

    result = run_cli("evict", "--apply", "--digest", listing.json["digest"])

    assert listing.code == 0, listing.err
    assert [gone["ticket"] for gone in listing.json["gone"]] == [QUALIFIED]
    assert result.json["evicted"] == [QUALIFIED]
    assert not closed_ticket.exists()


def test_apply_with_a_digest_that_no_longer_matches_deletes_nothing(
    run_cli, closed_ticket, stub_issue, sdlc_home
):
    digest = run_cli("evict").json["digest"]
    stub_issue(number=1235, issue={"state": "closed"})
    assert run_cli("fetch", "github:1235").code == 0
    stub_issue(issue={"state": "closed"})

    result = run_cli("evict", "--apply", "--digest", digest)

    assert result.code == 1
    assert "changed since it was listed" in result.err
    assert closed_ticket.is_dir()
    assert (sdlc_home / "acme" / "billing-app" / "github" / "1235").is_dir()


def test_apply_without_a_digest_is_refused(run_cli, closed_ticket):
    result = run_cli("evict", "--apply")

    assert result.code == 1
    assert "--digest" in result.err
    assert closed_ticket.is_dir()


def test_a_closed_work_item_is_listed_and_evicted(
    run_cli, bound, stub_work_item, az_stub, sdlc_home
):
    stub_work_item(fields={"System.State": "Closed"})
    assert run_cli("fetch", "ado:1234").code == 0
    az_stub.respond(
        "https://dev.azure.com/acme/_apis/wit/workItems/1234?fields=System.Rev",
        {"id": 1234, "rev": 7, "fields": {"System.Rev": 7}},
    )
    az_stub.respond(
        "https://dev.azure.com/acme/billing-app/_apis/wit/workitemtypes/User%20Story/states",
        {"value": [{"name": "Closed", "category": "Completed"}]},
    )
    listing = run_cli("evict")

    result = run_cli("evict", "--apply", "--digest", listing.json["digest"])

    assert listing.code == 0, listing.err
    assert [ticket["ticket"] for ticket in listing.json["delivered"]] == [
        "acme/billing-app/ado:1234"
    ]
    assert result.json["evicted"] == ["acme/billing-app/ado:1234"]
    assert not (sdlc_home / "acme" / "billing-app" / "ado").exists()
