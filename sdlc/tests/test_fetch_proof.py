"""`fetch` mirrors a remote ticket's proof comments: each one marked upstream becomes a file in `proofs/`."""

import json
from pathlib import Path

import pytest

GITHUB = "acme/billing-app/github/1234"
ADO = "acme/billing-app/ado/1234"
ADO_BOTH = ["--coordinate", "organization=acme", "--coordinate", "project=billing-app"]

PROOF = "✅ 2 proved — QA @ api@8b6f2655\n\n**AC1** Expired invitations are rejected.\n"


def posted(name: str, proof: str = PROOF) -> str:
    return f"sdlc-proof `{name}`\n\n{proof}"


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
def github_with_comments(stub_issue):
    def register(*bodies: str) -> None:
        stub_issue(
            comments=[
                {"id": number, "body": body, "user": {"login": "pablo"}}
                for number, body in enumerate(bodies, start=1)
            ]
        )

    return register


@pytest.fixture
def ado_with_comments(stub_work_item):
    def register(*texts: str) -> None:
        stub_work_item(
            comments=[
                {
                    "id": number,
                    "text": text,
                    "format": "markdown",
                    "createdBy": {"displayName": "Pablo", "uniqueName": "pablo@acme"},
                }
                for number, text in enumerate(texts, start=1)
            ]
        )

    return register


def proofs_of(sdlc_home: Path, ticket: str) -> dict[str, str]:
    directory = sdlc_home / ticket / "proofs"
    if not directory.is_dir():
        return {}
    return {
        path.name: path.read_text(encoding="utf-8")
        for path in sorted(directory.iterdir())
        if path.is_file()
    }


def test_a_marked_github_comment_becomes_a_proof_file_named_by_its_marker(
    run_cli, bound, github_with_comments, sdlc_home
):
    github_with_comments(posted("2026-12-18T14-05-09Z"))

    result = run_cli("fetch", "github:1234")

    assert result.code == 0, result.err
    assert proofs_of(sdlc_home, GITHUB) == {"2026-12-18T14-05-09Z.md": PROOF}


def test_comments_without_the_proof_marker_on_their_first_line_are_not_proofs(
    run_cli, bound, github_with_comments, sdlc_home
):
    github_with_comments(
        "Did it pass?",
        "Quoting it: sdlc-proof `2026-12-18T14-05-09Z`",
        "sdlc-proof `2026-12-18T14-05-09Z` and then some",
        "sdlc-proof `../../escape`\n\nNot a proof",
    )

    result = run_cli("fetch", "github:1234")

    assert result.code == 0, result.err
    assert proofs_of(sdlc_home, GITHUB) == {}


def test_a_proof_posted_twice_is_mirrored_once_from_its_first_comment(
    run_cli, bound, github_with_comments, sdlc_home
):
    github_with_comments(
        posted("2026-12-18T14-05-09Z"),
        posted("2026-12-18T14-05-09Z", "A second post of the same proof.\n"),
    )

    result = run_cli("fetch", "github:1234")

    assert result.code == 0, result.err
    assert proofs_of(sdlc_home, GITHUB) == {"2026-12-18T14-05-09Z.md": PROOF}


def test_an_existing_proof_file_is_never_overwritten(
    run_cli, bound, github_with_comments, sdlc_home
):
    github_with_comments(posted("2026-12-18T14-05-09Z"))
    run_cli("fetch", "github:1234")
    kept = sdlc_home / GITHUB / "proofs" / "2026-12-18T14-05-09Z.md"
    kept.write_text("kept as it was\n", encoding="utf-8")

    result = run_cli("fetch", "github:1234")

    assert result.code == 0, result.err
    assert kept.read_text(encoding="utf-8") == "kept as it was\n"


def test_a_proof_comment_is_not_mirrored_into_the_journal(
    run_cli, bound, github_with_comments, sdlc_home
):
    github_with_comments(posted("2026-12-18T14-05-09Z"))

    run_cli("fetch", "github:1234")

    assert not (sdlc_home / GITHUB / "journal").exists()


def test_a_marked_work_item_comment_becomes_a_proof_file_and_is_reported(
    run_cli, bound, ado_with_comments, sdlc_home
):
    ado_with_comments(posted("2026-12-18T14-05-09Z"))

    result = run_cli("fetch", "ado:1234", *ADO_BOTH)

    assert result.code == 0, result.err
    assert proofs_of(sdlc_home, ADO) == {"2026-12-18T14-05-09Z.md": PROOF}
    assert result.json["fetched"]["proofs"] == {
        "written": ["2026-12-18T14-05-09Z.md"],
        "kept": [],
    }


ADO_ITEM = "https://dev.azure.com/acme/_apis/wit/workItems/1234"


def keep_proof(sdlc_home: Path, ticket: str, name: str) -> None:
    """The proof this machine posted, already in `proofs/`."""
    (sdlc_home / ticket / "proofs").mkdir(exist_ok=True)
    (sdlc_home / ticket / "proofs" / f"{name}.md").write_text(PROOF, encoding="utf-8")


def test_a_github_issue_changed_only_by_a_proof_comment_it_holds_says_only_sdlc_moved(
    run_cli, bound, github_with_comments, sdlc_home
):
    github_with_comments("Did it pass?")
    run_cli("fetch", "github:1234")
    github_with_comments("Did it pass?", posted("2026-12-18T14-05-09Z"))
    keep_proof(sdlc_home, GITHUB, "2026-12-18T14-05-09Z")

    report = run_cli("fetch", "github:1234", "--check").json

    assert report["changed"] is True
    assert report["status"] == "journal_only"


def test_a_work_item_whose_rev_moved_only_for_a_proof_comment_it_holds_says_only_sdlc_moved(
    run_cli, bound, stub_work_item, az_stub, sdlc_home
):
    stub_work_item(
        rev=7,
        fields={"System.ChangedDate": "2026-12-18T10:00:00Z", "System.CommentCount": 0},
    )
    run_cli("fetch", "ado:1234", *ADO_BOTH)
    stub_work_item(
        rev=8,
        fields={"System.ChangedDate": "2026-12-18T14:05:12Z", "System.CommentCount": 1},
        comments=[
            {
                "id": 1,
                "text": posted("2026-12-18T14-05-09Z"),
                "createdBy": {"displayName": "Pablo"},
            }
        ],
    )
    az_stub.respond(f"{ADO_ITEM}?fields=System.Rev", {"id": 1234, "rev": 8})
    keep_proof(sdlc_home, ADO, "2026-12-18T14-05-09Z")

    report = run_cli("fetch", "ado:1234", *ADO_BOTH, "--check").json

    assert report["changed"] is True
    assert report["status"] == "journal_only"


def test_a_proof_posted_elsewhere_and_not_yet_in_proofs_calls_for_a_sync(
    run_cli, bound, github_with_comments
):
    github_with_comments("Did it pass?")
    run_cli("fetch", "github:1234")
    github_with_comments("Did it pass?", posted("2026-12-18T14-05-09Z"))

    report = run_cli("fetch", "github:1234", "--check").json

    assert report["status"] == "journal_unmirrored"
    assert report["proofs"] == {
        "upstream": ["2026-12-18T14-05-09Z.md"],
        "unmirrored": ["2026-12-18T14-05-09Z.md"],
    }


SHOT = "https://github.com/user-attachments/assets/0f8e6b9a-3c1d-4e2f-9a7b-5c6d7e8f9a0b"
ADO_SHOT = "https://dev.azure.com/acme/billing-app/_apis/wit/attachments/5f3c?fileName=claim-1.png"


def test_a_github_proofs_images_are_recorded_and_never_downloaded(
    run_cli, bound, github_with_comments, gh_stub, sdlc_home
):
    github_with_comments(posted("2026-12-18T14-05-09Z", PROOF + f"\n![AC1]({SHOT})\n"))

    result = run_cli("fetch", "github:1234")

    assert result.code == 0, result.err
    [shot] = json.loads((sdlc_home / GITHUB / "raw" / "raw.json").read_text("utf-8"))["attachments"]
    assert shot["url"] == SHOT
    assert shot["local_filename"] is None
    assert shot["not_downloaded"] == "a proof's image"
    assert not any(SHOT in " ".join(call) for call in gh_stub.calls)
    assert result.json["fetched"]["attachments"]["downloaded"] == 0


def test_a_work_items_proof_images_are_recorded_and_never_downloaded(
    run_cli, bound, stub_work_item, az_stub, sdlc_home
):
    stub_work_item(
        comments=[
            {
                "id": 1,
                "text": posted("2026-12-18T14-05-09Z", PROOF + f"\n![AC1]({ADO_SHOT})\n"),
                "createdBy": {"displayName": "Pablo"},
            }
        ]
    )

    result = run_cli("fetch", "ado:1234", *ADO_BOTH)

    assert result.code == 0, result.err
    [shot] = json.loads((sdlc_home / ADO / "raw" / "raw.json").read_text("utf-8"))["attachments"]
    assert shot["local_filename"] is None
    assert shot["not_downloaded"] == "a proof's image"
    assert not az_stub.asked_for("attachments/5f3c")
    assert result.json["fetched"]["attachments"]["failed"] == []
