"""`diagnosis post` posts a diagnosis as one comment, then mirrors it back; a local ticket keeps it as a file."""

from pathlib import Path

import pytest

GITHUB = "acme/billing-app/github/1234"
ADO = "acme/billing-app/ado/1234"
BASE = "repos/acme/billing-app/issues/1234"
ADO_BOTH = ["--coordinate", "organization=acme", "--coordinate", "project=billing-app"]
ADO_ITEM = "https://dev.azure.com/acme/_apis/wit/workItems/1234"
ADO_COMMENTS = (
    "https://dev.azure.com/acme/billing-app/_apis/wit/workItems/1234/comments"
)
LOCAL = "acme/billing-app/local:retry-exports"
NAME = "2026-12-29T10-00-00Z"
PLAN = "sdlc-plan\n\nNo plan yet.\n"

DIAGNOSIS = (
    "✅ **Confirmed** — the export job skips tenants without a region.\n\n"
    "**Evidence** 12 runs, 12 skipped.\n\n"
    "<details>\n<summary>Ruled out</summary>\n\n- A timeout: no run passed 40 s.\n\n</details>\n"
)


def posted(diagnosis: str = DIAGNOSIS, name: str = NAME) -> str:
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
def body_file(tmp_path: Path):
    def write(text: str = posted()) -> Path:
        path = tmp_path / "diagnosis.md"
        path.write_text(text, encoding="utf-8")
        return path

    return write


def comment(number: int, body: str) -> dict:
    return {
        "id": number,
        "node_id": f"IC_{number}",
        "html_url": url_of(number),
        "body": body,
        "user": {"login": "pablo"},
    }


def url_of(number: int) -> str:
    return f"https://github.com/acme/billing-app/issues/1234#issuecomment-{number}"


@pytest.fixture
def mirrored_with_plan(run_cli, bound, stub_issue):
    """A mirrored issue that already has its plan comment."""
    stub_issue(comments=[comment(900, PLAN)])
    assert run_cli("fetch", "github:1234").code == 0


def test_a_diagnosis_is_posted_verbatim_as_one_comment_and_mirrored_back(
    run_cli, mirrored_with_plan, gh_stub, body_file, sdlc_home
):
    gh_stub.respond_writing(
        f"POST {BASE}/comments", f"{BASE}/comments", comment(902, posted())
    )

    result = run_cli(
        "diagnosis", "post", "github:1234", "--body-file", str(body_file())
    )

    assert result.code == 0, result.err
    [sent] = gh_stub.inputs
    assert sent["input"] == {"body": posted()}
    assert result.json["comment"] == {"id": 902, "url": url_of(902)}
    assert result.json["diagnoses"]["written"] == [f"{NAME}.md"]
    mirrored = sdlc_home / GITHUB / "diagnoses" / f"{NAME}.md"
    assert mirrored.read_text(encoding="utf-8") == DIAGNOSIS


def test_the_revision_check_after_a_post_lets_an_edit_or_a_plan_go_on(
    run_cli, mirrored_with_plan, gh_stub, body_file
):
    gh_stub.respond_writing(
        f"POST {BASE}/comments", f"{BASE}/comments", comment(902, posted())
    )
    assert (
        run_cli(
            "diagnosis", "post", "github:1234", "--body-file", str(body_file())
        ).code
        == 0
    )

    report = run_cli("fetch", "github:1234", "--check").json

    assert report["status"] in ("unchanged", "journal_only")
    assert report["diagnoses"] == {"upstream": [f"{NAME}.md"], "unmirrored": []}


def test_a_local_plan_never_published_goes_up_before_the_diagnosis_and_is_not_lost(
    run_cli, bound, stub_issue, gh_stub, body_file, sdlc_home
):
    stub_issue()
    assert run_cli("fetch", "github:1234").code == 0
    plan_file = sdlc_home / GITHUB / "plan.md"
    plan_file.write_text("# Implementation Plan\n\nKeep me.\n", encoding="utf-8")
    gh_stub.respond_writing_in_turn(
        f"POST {BASE}/comments",
        f"{BASE}/comments",
        comment(901, "sdlc-plan\n\n# Implementation Plan\n\nKeep me.\n"),
        comment(902, posted()),
    )

    result = run_cli(
        "diagnosis", "post", "github:1234", "--body-file", str(body_file())
    )

    assert result.code == 0, result.err
    assert "Keep me." in gh_stub.inputs[0]["input"]["body"]
    assert "Keep me." in plan_file.read_text(encoding="utf-8")


def test_a_ticket_without_a_plan_comment_gets_the_placeholder_plan_before_the_diagnosis(
    run_cli, bound, stub_issue, gh_stub, body_file
):
    stub_issue()
    assert run_cli("fetch", "github:1234").code == 0
    gh_stub.respond_writing(
        f"POST {BASE}/comments", f"{BASE}/comments", comment(901, PLAN)
    )

    result = run_cli(
        "diagnosis", "post", "github:1234", "--body-file", str(body_file())
    )

    assert result.code == 0, result.err
    posts = [call["input"]["body"] for call in gh_stub.inputs if "POST" in call["args"]]
    assert posts == [PLAN, posted()]


def test_a_ticket_edited_upstream_still_gets_the_diagnosis_and_its_edit_waits_for_a_sync(
    run_cli, mirrored_with_plan, stub_issue, gh_stub, body_file, sdlc_home
):
    stub_issue(issue={"title": "Now something else"}, comments=[comment(900, PLAN)])
    raw = sdlc_home / GITHUB / "raw" / "raw.json"
    before = raw.read_bytes()
    gh_stub.respond_writing(
        f"POST {BASE}/comments", f"{BASE}/comments", comment(902, posted())
    )

    result = run_cli(
        "diagnosis", "post", "github:1234", "--body-file", str(body_file())
    )

    assert result.code == 0, result.err
    assert (sdlc_home / GITHUB / "diagnoses" / f"{NAME}.md").exists()
    assert raw.read_bytes() == before
    assert run_cli("fetch", "github:1234", "--check").json["status"] == "changed"


def test_a_body_that_does_not_open_with_the_marker_is_refused_before_any_write(
    run_cli, mirrored_with_plan, gh_stub, body_file
):
    result = run_cli(
        "diagnosis", "post", "github:1234", "--body-file", str(body_file(DIAGNOSIS))
    )

    assert result.code == 1
    assert "marker line" in result.err
    assert "diagnoses.md" in result.err
    assert gh_stub.inputs == []


def test_a_diagnosis_already_upstream_is_refused_before_any_write(
    run_cli, bound, stub_issue, gh_stub, body_file
):
    stub_issue(comments=[comment(900, PLAN), comment(901, posted())])
    assert run_cli("fetch", "github:1234").code == 0

    result = run_cli(
        "diagnosis", "post", "github:1234", "--body-file", str(body_file())
    )

    assert result.code == 1
    assert "already holds the diagnosis" in result.err
    assert gh_stub.inputs == []


def test_a_failed_post_leaves_the_body_file_and_the_mirror_as_they_were(
    run_cli, mirrored_with_plan, gh_stub, body_file, sdlc_home
):
    path = body_file()
    gh_stub.fail(f"POST {BASE}/comments", "HTTP 502: Bad Gateway")

    result = run_cli("diagnosis", "post", "github:1234", "--body-file", str(path))

    assert result.code == 1
    assert "502" in result.err
    assert path.read_text(encoding="utf-8") == posted()
    assert not (sdlc_home / GITHUB / "diagnoses").exists()


def test_a_work_item_gets_one_markdown_comment_with_its_details_under_a_heading(
    run_cli, bound, stub_work_item, az_stub, body_file, sdlc_home
):
    plan_comment = {"id": 500, "text": PLAN, "createdBy": {"displayName": "Pablo"}}
    stub_work_item(comments=[plan_comment])
    az_stub.respond(f"{ADO_ITEM}?fields=System.Rev", {"rev": 7})
    assert run_cli("fetch", "ado:1234", *ADO_BOTH).code == 0
    az_stub.respond_commenting(
        f"{ADO_COMMENTS}?format=markdown", ADO_COMMENTS, {"id": 502, "version": 1}
    )

    result = run_cli(
        "diagnosis", "post", "ado:1234", *ADO_BOTH, "--body-file", str(body_file())
    )

    assert result.code == 0, result.err
    [sent] = az_stub.inputs
    assert "format=markdown" in sent["args"]
    assert "#### Ruled out\n\n- A timeout" in sent["input"]["text"]
    assert "<details>" not in sent["input"]["text"]
    assert result.json["comment"] == {"id": 502}
    mirrored = sdlc_home / ADO / "diagnoses" / f"{NAME}.md"
    assert "#### Ruled out" in mirrored.read_text(encoding="utf-8")


@pytest.fixture
def local_ticket(make_ticket):
    directory = make_ticket("acme", "billing-app", "local", "retry-exports")
    (directory / "ticket.json").write_text(
        '{"source": "local", "id": "retry-exports", "type": "bug"}', encoding="utf-8"
    )
    (directory / "raw").mkdir()
    (directory / "raw" / "ticket.md").write_text("# Retry exports\n", encoding="utf-8")
    return directory


def test_a_local_ticket_keeps_the_diagnosis_in_its_diagnoses_directory(
    run_cli, local_ticket, gh_stub, az_stub, body_file
):
    result = run_cli("diagnosis", "post", LOCAL, "--body-file", str(body_file()))

    assert result.code == 0, result.err
    kept = local_ticket / "diagnoses" / f"{NAME}.md"
    assert kept.read_text(encoding="utf-8") == DIAGNOSIS
    assert result.json["comment"] == {"path": str(kept)}
    assert gh_stub.calls == []
    assert az_stub.calls == []


def test_a_local_diagnosis_already_kept_is_refused_and_never_overwritten(
    run_cli, local_ticket, body_file
):
    path = body_file()
    assert run_cli("diagnosis", "post", LOCAL, "--body-file", str(path)).code == 0
    kept = local_ticket / "diagnoses" / f"{NAME}.md"
    kept.write_text("kept as it was\n", encoding="utf-8")

    result = run_cli("diagnosis", "post", LOCAL, "--body-file", str(path))

    assert result.code == 1
    assert "already holds the diagnosis" in result.err
    assert kept.read_text(encoding="utf-8") == "kept as it was\n"
