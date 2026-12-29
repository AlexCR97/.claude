"""`fetch` mirrors a remote ticket's diagnosis comments into `diagnoses/`, and never takes one for a change to the ticket."""

from pathlib import Path

import pytest

GITHUB = "acme/billing-app/github/1234"
ADO = "acme/billing-app/ado/1234"
ADO_BOTH = ["--coordinate", "organization=acme", "--coordinate", "project=billing-app"]
ADO_ITEM = "https://dev.azure.com/acme/_apis/wit/workItems/1234"

NAME = "2026-12-29T10-00-00Z"
DIAGNOSIS = "🔴 Confirmed: the export job skips tenants without a region.\n\n**Evidence** 12 runs.\n"


def posted(name: str = NAME, diagnosis: str = DIAGNOSIS) -> str:
    return f"sdlc-diagnosis `{name}`\n\n{diagnosis}"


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


def diagnoses_of(sdlc_home: Path, ticket: str) -> dict[str, str]:
    directory = sdlc_home / ticket / "diagnoses"
    if not directory.is_dir():
        return {}
    return {
        path.name: path.read_text(encoding="utf-8")
        for path in sorted(directory.iterdir())
    }


def test_a_marked_github_comment_becomes_a_diagnosis_file_and_is_reported(
    run_cli, bound, github_with_comments, sdlc_home
):
    github_with_comments("It fails for us too", posted())

    result = run_cli("fetch", "github:1234")

    assert result.code == 0, result.err
    assert diagnoses_of(sdlc_home, GITHUB) == {f"{NAME}.md": DIAGNOSIS}
    assert result.json["fetched"]["diagnoses"] == {"written": [f"{NAME}.md"], "kept": []}


def test_a_marked_work_item_comment_becomes_a_diagnosis_file(
    run_cli, bound, stub_work_item, sdlc_home
):
    stub_work_item(
        comments=[{"id": 1, "text": posted(), "createdBy": {"displayName": "Pablo"}}]
    )

    result = run_cli("fetch", "ado:1234", *ADO_BOTH)

    assert result.code == 0, result.err
    assert diagnoses_of(sdlc_home, ADO) == {f"{NAME}.md": DIAGNOSIS}


def test_comments_without_the_diagnosis_marker_on_their_first_line_are_not_diagnoses(
    run_cli, bound, github_with_comments, sdlc_home
):
    github_with_comments(
        "Any idea why?",
        f"Quoting it: sdlc-diagnosis `{NAME}`",
        f"sdlc-diagnosis `{NAME}` and then some",
        "sdlc-diagnosis `../../escape`\n\nNot a diagnosis",
    )

    result = run_cli("fetch", "github:1234")

    assert result.code == 0, result.err
    assert diagnoses_of(sdlc_home, GITHUB) == {}


def test_an_existing_diagnosis_file_is_never_overwritten(
    run_cli, bound, github_with_comments, sdlc_home
):
    github_with_comments(posted())
    run_cli("fetch", "github:1234")
    kept = sdlc_home / GITHUB / "diagnoses" / f"{NAME}.md"
    kept.write_text("kept as it was\n", encoding="utf-8")

    result = run_cli("fetch", "github:1234")

    assert result.code == 0, result.err
    assert kept.read_text(encoding="utf-8") == "kept as it was\n"


def keep_diagnosis(sdlc_home: Path, ticket: str) -> None:
    """The diagnosis this machine posted, already in `diagnoses/`."""
    (sdlc_home / ticket / "diagnoses").mkdir(exist_ok=True)
    (sdlc_home / ticket / "diagnoses" / f"{NAME}.md").write_text(DIAGNOSIS, encoding="utf-8")


def test_a_github_issue_changed_only_by_a_diagnosis_it_holds_says_only_sdlc_moved(
    run_cli, bound, github_with_comments, sdlc_home
):
    github_with_comments("It fails for us too")
    run_cli("fetch", "github:1234")
    github_with_comments("It fails for us too", posted())
    keep_diagnosis(sdlc_home, GITHUB)

    report = run_cli("fetch", "github:1234", "--check").json

    assert report["changed"] is True
    assert report["status"] == "journal_only"


def test_a_work_item_whose_rev_moved_only_for_a_diagnosis_it_holds_says_only_sdlc_moved(
    run_cli, bound, stub_work_item, az_stub, sdlc_home
):
    stub_work_item(rev=7, fields={"System.CommentCount": 0})
    run_cli("fetch", "ado:1234", *ADO_BOTH)
    stub_work_item(
        rev=8,
        fields={"System.CommentCount": 1},
        comments=[{"id": 1, "text": posted(), "createdBy": {"displayName": "Pablo"}}],
    )
    az_stub.respond(f"{ADO_ITEM}?fields=System.Rev", {"id": 1234, "rev": 8})
    keep_diagnosis(sdlc_home, ADO)

    report = run_cli("fetch", "ado:1234", *ADO_BOTH, "--check").json

    assert report["changed"] is True
    assert report["status"] == "journal_only"


def test_a_diagnosis_posted_elsewhere_and_not_yet_mirrored_calls_for_a_sync(
    run_cli, bound, github_with_comments
):
    github_with_comments("It fails for us too")
    run_cli("fetch", "github:1234")
    github_with_comments("It fails for us too", posted())

    report = run_cli("fetch", "github:1234", "--check").json

    assert report["status"] == "journal_unmirrored"
    assert report["diagnoses"] == {
        "upstream": [f"{NAME}.md"],
        "unmirrored": [f"{NAME}.md"],
    }
