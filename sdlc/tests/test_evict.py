"""`evict`: list the delivered remote tickets in a scope, and with `--apply` delete exactly the batch listed."""

import hashlib
import subprocess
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


def progress_plan(*rows: tuple[str, str]) -> dict:
    """A published plan comment whose Progress table holds `rows`, each a phase name and its status."""
    table = "".join(
        f"| [{name}](#anchor) | TDD | {status} |\n" for name, status in rows
    )
    return comment(
        901,
        "sdlc-plan\n\n# Plan\n\n## Progress\n\n| Phase | Activity | Status |\n"
        f"| --- | --- | --- |\n{table}\n## Pull requests\n\nNone yet.\n",
    )


def test_a_numbered_phase_not_done_holds_the_ticket_back(
    run_cli, bound, stub_issue, sdlc_home
):
    stub_issue(
        issue={"state": "closed"},
        comments=[
            progress_plan(
                ("Prerequisites", "[ ] Pending"),
                ("Phase 1: Cache the ledger", "[x] Done"),
                ("Phase 2: Review and deliver", "[!] Blocked"),
                ("Phase 3: Proof", "[ ] Pending"),
            )
        ],
    )
    assert run_cli("fetch", "github:1234").code == 0
    listing = run_cli("evict")

    result = run_cli("evict", "--apply", "--digest", listing.json["digest"])

    assert listing.code == 0, listing.err
    [held] = listing.json["held_back"]
    assert held["ticket"] == QUALIFIED
    assert "Phase 2: Review and deliver ([!] Blocked)" in held["reason"]
    assert "Phase 3: Proof ([ ] Pending)" in held["reason"]
    assert "Prerequisites" not in held["reason"]
    assert "Phase 1" not in held["reason"]
    assert result.json["evicted"] == []
    assert (sdlc_home / GITHUB).is_dir()


def test_a_progress_table_with_an_estimate_column_is_read_by_its_last_cell(
    run_cli, bound, stub_issue
):
    plan = (
        "sdlc-plan\n\n# Plan\n\n## Progress\n\n"
        "| Phase | Activity | Estimate | Status |\n| --- | --- | --- | --- |\n"
        "| [Phase 1: Remove the prompt (~0.1 hrs)](#phase-1) | Docs | ~0.1 hrs | [x] Done |\n"
        "| [Phase 2: Review and deliver (~0.2 hrs)](#phase-2) | Human Review | ~0.2 hrs "
        "| [~] In Progress (#374 merged; freeze left) |\n"
    )
    stub_issue(issue={"state": "closed"}, comments=[comment(901, plan)])
    assert run_cli("fetch", "github:1234").code == 0

    result = run_cli("evict")

    [held] = result.json["held_back"]
    assert held["reason"] == (
        "the plan has phases not done: Phase 2: Review and deliver (~0.2 hrs) "
        "([~] In Progress (#374 merged; freeze left))"
    )


def test_a_pending_prerequisites_row_alone_does_not_hold_the_ticket_back(
    run_cli, bound, stub_issue
):
    stub_issue(
        issue={"state": "closed"},
        comments=[
            progress_plan(
                ("Prerequisites", "[ ] Pending"),
                ("Phase 1: Cache the ledger", "[x] Done"),
            )
        ],
    )
    assert run_cli("fetch", "github:1234").code == 0

    result = run_cli("evict")

    assert result.code == 0, result.err
    assert result.json["held_back"] == []
    assert [entry["ticket"] for entry in result.json["delivered"]] == [QUALIFIED]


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
    gh_stub.respond("repos/acme/billing-app", {"full_name": "acme/billing-app"})
    gh_stub.fail(ISSUE, "gh: Not Found (HTTP 404)")
    listing = run_cli("evict")

    result = run_cli("evict", "--apply", "--digest", listing.json["digest"])

    assert listing.code == 0, listing.err
    assert [gone["ticket"] for gone in listing.json["gone"]] == [QUALIFIED]
    assert result.json["evicted"] == [QUALIFIED]
    assert not closed_ticket.exists()


@pytest.mark.parametrize(
    "missing",
    [f"{ISSUE}/dependencies/blocked_by", "repos/acme/billing-app"],
)
def test_a_not_found_answer_that_is_not_the_ticket_itself_skips_it(
    run_cli, closed_ticket, gh_stub, missing
):
    gh_stub.respond("repos/acme/billing-app", {"full_name": "acme/billing-app"})
    if missing == "repos/acme/billing-app":
        gh_stub.fail(ISSUE, "gh: Not Found (HTTP 404)")
    gh_stub.fail(missing, "gh: Not Found (HTTP 404)")
    digest = run_cli("evict").json["digest"]

    result = run_cli("evict", "--apply", "--digest", digest)

    assert result.json["gone"] == []
    assert [skipped["ticket"] for skipped in result.json["skipped"]] == [QUALIFIED]
    assert closed_ticket.is_dir()


def test_a_pull_request_on_no_known_host_skips_the_ticket(run_cli, closed_ticket):
    (closed_ticket / "plan.md").write_text(
        "# Plan\n\n## Pull requests\n\n- https://example.test/pulls/7\n",
        encoding="utf-8",
    )

    result = run_cli("evict")

    assert result.code == 0, result.err
    [skipped] = result.json["skipped"]
    assert skipped["ticket"] == QUALIFIED
    assert "https://example.test/pulls/7" in skipped["error"]


def test_an_include_that_names_no_held_back_ticket_is_refused(run_cli, closed_ticket):
    digest = run_cli("evict").json["digest"]

    result = run_cli(
        "evict",
        "--apply",
        "--digest",
        digest,
        "--include",
        "acme/billing-app/github:99",
    )

    assert result.code == 1
    assert "acme/billing-app/github:99" in result.err
    assert closed_ticket.is_dir()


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


BRANCH = "feat/1234-cache-ledger"
MERGED = {
    "number": 12,
    "url": PULL,
    "state": "MERGED",
    "isDraft": False,
    "reviewDecision": "",
    "statusCheckRollup": [],
}


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=True
    ).stdout.strip()


@pytest.fixture
def ticket_worktree(
    run_cli, bound, stub_issue, gh_stub, make_repository, write_config, tmp_path
) -> tuple[Path, Path]:
    """A closed ticket whose published plan names a pushed ticket worktree, and that worktree's clone."""
    clone = make_repository("billing-app")
    worktree = tmp_path / "worktrees" / "billing-app" / BRANCH.replace("/", "-")
    worktree.parent.mkdir(parents=True)
    clone.git("worktree", "add", "-b", BRANCH, str(worktree))
    git(worktree, "commit", "--allow-empty", "-m", "cache the ledger")
    git(worktree, "push", "-u", "origin", BRANCH)
    clone.git("remote", "set-url", "origin", "https://github.com/acme/billing-app.git")
    write_config(
        "acme/billing-app/product.json",
        {
            "sources": {"github": {"repository": "billing-app"}},
            "worktree_root": str(tmp_path / "worktrees"),
        },
    )
    plan = (
        "sdlc-plan\n\n# Plan\n\n## Workspace\n\n### Worktrees\n\n"
        f"| Repository | Branch | Kind |\n| --- | --- | --- |\n| billing-app | {BRANCH} | linked |\n\n"
        "## Pull requests\n\nNone yet.\n"
    )
    stub_issue(issue={"state": "closed"}, comments=[comment(901, plan)])
    gh_stub.respond(f"pr list acme/billing-app {BRANCH}", [MERGED])
    assert run_cli("fetch", "github:1234").code == 0
    return clone.path, worktree


def test_a_clean_pushed_worktree_is_removed_with_its_merged_branch_only_under_worktrees(
    run_cli, ticket_worktree
):
    _clone, worktree = ticket_worktree
    listing = run_cli("evict")
    [listed] = listing.json["delivered"]
    digest = listing.json["digest"]

    assert listing.code == 0, listing.err
    assert listed["worktrees"] == [
        {
            "repository": "billing-app",
            "branch": BRANCH,
            "path": str(worktree),
            "removable": True,
            "reason": "clean, and pushed to its upstream",
            "branch_deletable": True,
        }
    ]

    kept = run_cli("evict", "--apply", "--digest", digest)
    assert kept.json["worktrees_removed"] == []
    assert worktree.is_dir()


def test_worktrees_removes_the_worktree_and_deletes_the_merged_branch(
    run_cli, ticket_worktree
):
    clone, worktree = ticket_worktree
    digest = run_cli("evict").json["digest"]

    result = run_cli("evict", "--apply", "--digest", digest, "--worktrees")

    assert result.code == 0, result.err
    assert result.json["worktrees_removed"] == [str(worktree)]
    assert result.json["branches_deleted"] == [BRANCH]
    assert not worktree.exists()
    assert git(clone, "branch", "--list", BRANCH) == ""


def test_a_worktree_with_uncommitted_changes_is_kept(run_cli, ticket_worktree):
    _clone, worktree = ticket_worktree
    (worktree / "draft.txt").write_text("half done", encoding="utf-8")
    listing = run_cli("evict")

    result = run_cli(
        "evict", "--apply", "--digest", listing.json["digest"], "--worktrees"
    )

    [found] = listing.json["delivered"][0]["worktrees"]
    assert found["removable"] is False
    assert found["reason"] == "it has uncommitted changes"
    assert result.json["worktrees_removed"] == []
    assert (worktree / "draft.txt").is_file()


def test_a_worktree_with_an_unpushed_commit_is_kept(run_cli, ticket_worktree):
    _clone, worktree = ticket_worktree
    git(worktree, "commit", "--allow-empty", "-m", "not pushed")
    listing = run_cli("evict")

    result = run_cli(
        "evict", "--apply", "--digest", listing.json["digest"], "--worktrees"
    )

    [found] = listing.json["delivered"][0]["worktrees"]
    assert found["reason"] == "1 commits are not pushed"
    assert result.json["worktrees_removed"] == []
    assert worktree.is_dir()


def test_a_branch_whose_pull_request_closed_unmerged_is_kept(
    run_cli, ticket_worktree, gh_stub
):
    clone, worktree = ticket_worktree
    gh_stub.respond(
        f"pr list acme/billing-app {BRANCH}", [{**MERGED, "state": "CLOSED"}]
    )
    digest = run_cli("evict").json["digest"]

    result = run_cli("evict", "--apply", "--digest", digest, "--worktrees")

    assert result.json["worktrees_removed"] == [str(worktree)]
    assert result.json["branches_deleted"] == []
    assert git(clone, "branch", "--list", BRANCH) != ""


def test_the_remote_branch_is_never_deleted(run_cli, ticket_worktree, tmp_path):
    digest = run_cli("evict").json["digest"]

    result = run_cli("evict", "--apply", "--digest", digest, "--worktrees")

    assert result.json["branches_deleted"] == [BRANCH]
    remote = tmp_path / "billing-app.git"
    assert git(remote, "branch", "--list", BRANCH) != ""


def test_a_work_item_whose_states_cannot_be_read_is_skipped(
    run_cli, bound, stub_work_item, az_stub
):
    stub_work_item(fields={"System.State": "Closed"})
    assert run_cli("fetch", "ado:1234").code == 0
    az_stub.respond(
        "https://dev.azure.com/acme/_apis/wit/workItems/1234?fields=System.Rev",
        {"id": 1234, "rev": 7, "fields": {"System.Rev": 7}},
    )

    result = run_cli("evict")

    assert result.code == 0, result.err
    assert result.json["delivered"] == []
    assert [skipped["ticket"] for skipped in result.json["skipped"]] == [
        "acme/billing-app/ado:1234"
    ]
