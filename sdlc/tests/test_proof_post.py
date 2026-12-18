"""`proof post` posts a proof directory as one comment, its key images attached, then mirrors it back."""

from pathlib import Path

import pytest

GITHUB = "acme/billing-app/github/1234"
BASE = "repos/acme/billing-app/issues/1234"
COMMENT_ROUTE = "issue comment 1234 acme/billing-app"
NAME = "2026-12-18T14-05-09Z"
PNG = b"\x89PNG\r\n\x1a\nproof"

PROOF = (
    "✅ 1 proved — QA @ api@8b6f2655\n\n"
    "**AC1** Expired invitations are rejected. Look at the red banner.\n\n"
    "![AC1: the rejection banner](./claim-1.png)\n"
)


def posted(proof: str = PROOF, name: str = NAME) -> str:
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
def proof_dir(tmp_path: Path):
    def write(text: str = posted(), images: tuple[str, ...] = ("claim-1.png",)) -> Path:
        directory = tmp_path / "proof"
        directory.mkdir()
        (directory / "comment.md").write_text(text, encoding="utf-8")
        for image in images:
            (directory / image).write_bytes(PNG)
        return directory

    return write


def comment(number: int, body: str) -> dict:
    return {"id": number, "node_id": f"IC_{number}", "body": body, "user": {"login": "pablo"}}


def url_of(number: int) -> str:
    return f"https://github.com/acme/billing-app/issues/1234#issuecomment-{number}"


@pytest.fixture
def mirrored_with_plan(run_cli, bound, stub_issue):
    """A mirrored issue that already has its plan comment."""
    stub_issue(comments=[comment(900, "sdlc-plan\n\nNo plan yet.\n")])
    assert run_cli("fetch", "github:1234").code == 0


def test_a_proof_directory_is_posted_as_one_comment_with_its_images_attached(
    run_cli, mirrored_with_plan, gh_stub, proof_dir, sdlc_home
):
    directory = proof_dir()
    gh_stub.respond_commenting(
        COMMENT_ROUTE, f"{BASE}/comments", url_of(902), comment(902, posted())
    )

    result = run_cli("proof", "post", "github:1234", "--dir", str(directory))

    assert result.code == 0, result.err
    [sent] = gh_stub.sent
    assert sent["body"] == posted()
    assert sent["attached"] == ["./claim-1.png#AC1: the rejection banner"]
    assert sent["found"] == [True]
    assert result.json["comment"] == {"id": 902, "url": url_of(902)}
    assert result.json["attached"] == ["claim-1.png"]
    assert result.json["dropped"] == []
    mirrored = sdlc_home / GITHUB / "proofs" / f"{NAME}.md"
    assert mirrored.read_text(encoding="utf-8") == PROOF


def test_a_ticket_without_a_plan_comment_gets_the_placeholder_plan_before_the_proof(
    run_cli, bound, stub_issue, gh_stub, proof_dir
):
    stub_issue()
    assert run_cli("fetch", "github:1234").code == 0
    gh_stub.respond_writing(
        f"POST {BASE}/comments",
        f"{BASE}/comments",
        comment(901, "sdlc-plan\n\nNo plan yet.\n"),
    )
    gh_stub.respond_commenting(
        COMMENT_ROUTE, f"{BASE}/comments", url_of(902), comment(902, posted())
    )

    result = run_cli("proof", "post", "github:1234", "--dir", str(proof_dir()))

    assert result.code == 0, result.err
    assert [call["input"]["body"] for call in gh_stub.inputs] == [
        "sdlc-plan\n\nNo plan yet.\n"
    ]
    assert len(gh_stub.sent) == 1
    assert result.json["plan"]["action"] == "created"
    assert run_cli("fetch", "github:1234", "--check").json["status"] == "unchanged"


def test_a_comment_without_the_proof_marker_is_refused_before_any_write(
    run_cli, mirrored_with_plan, gh_stub, proof_dir
):
    directory = proof_dir(text=PROOF)

    result = run_cli("proof", "post", "github:1234", "--dir", str(directory))

    assert result.code != 0
    assert "sdlc-proof" in result.err
    assert gh_stub.sent == []


def test_an_image_the_directory_lacks_is_refused_before_any_write(
    run_cli, mirrored_with_plan, gh_stub, proof_dir
):
    directory = proof_dir(images=())

    result = run_cli("proof", "post", "github:1234", "--dir", str(directory))

    assert result.code != 0
    assert "claim-1.png" in result.err
    assert gh_stub.sent == []


def test_a_failed_post_exits_with_the_error_and_leaves_the_directory_and_mirror_as_they_were(
    run_cli, mirrored_with_plan, gh_stub, proof_dir, sdlc_home
):
    directory = proof_dir()
    gh_stub.fail(COMMENT_ROUTE, "HTTP 502: Bad Gateway")
    before = sorted(path.name for path in directory.iterdir())

    result = run_cli("proof", "post", "github:1234", "--dir", str(directory))

    assert result.code != 0
    assert "HTTP 502" in result.err
    assert "same `proof post` again" in result.err
    assert sorted(path.name for path in directory.iterdir()) == before
    assert not (sdlc_home / GITHUB / "proofs").exists()


def test_a_proof_already_upstream_is_refused_before_any_write(
    run_cli, bound, stub_issue, gh_stub, proof_dir
):
    stub_issue(
        comments=[comment(900, "sdlc-plan\n\nNo plan yet.\n"), comment(902, posted())]
    )
    assert run_cli("fetch", "github:1234").code == 0

    result = run_cli("proof", "post", "github:1234", "--dir", str(proof_dir()))

    assert result.code != 0
    assert "posted once" in result.err
    assert gh_stub.sent == []


TEXT_ONLY = (
    "✅ 1 proved — QA @ api@8b6f2655\n\n"
    "**AC1** Expired invitations are rejected. Look at the red banner.\n\n"
    "_Image left out: AC1: the rejection banner (`claim-1.png`)._\n"
)


def test_a_gh_older_than_2_99_posts_the_proof_as_text_naming_the_images_left_out(
    run_cli, mirrored_with_plan, gh_stub, proof_dir
):
    gh_stub.route("--version", {"stdout": "gh version 2.95.0 (2026-06-17)\n"})
    gh_stub.respond_writing(
        f"POST {BASE}/comments", f"{BASE}/comments", comment(902, posted(TEXT_ONLY))
    )

    result = run_cli("proof", "post", "github:1234", "--dir", str(proof_dir()))

    assert result.code == 0, result.err
    assert gh_stub.sent == []
    [call] = [call for call in gh_stub.inputs if "POST" in call["args"]]
    expected = posted(TEXT_ONLY) + (
        "\n_Images were left out: gh 2.95.0 cannot attach them; gh 2.99 or later can._\n"
    )
    assert call["input"] == {"body": expected}
    assert result.json["attached"] == []
    assert result.json["dropped"] == [
        {"name": "claim-1.png", "reason": "gh 2.95.0 cannot attach them; gh 2.99 or later can"}
    ]


def test_an_upload_gh_refuses_falls_back_to_the_text_naming_the_images_left_out(
    run_cli, mirrored_with_plan, gh_stub, proof_dir
):
    gh_stub.fail(COMMENT_ROUTE, "failed to upload claim-1.png: HTTP 404")
    gh_stub.respond_writing(
        f"POST {BASE}/comments", f"{BASE}/comments", comment(902, posted(TEXT_ONLY))
    )

    result = run_cli("proof", "post", "github:1234", "--dir", str(proof_dir()))

    assert result.code == 0, result.err
    [call] = [call for call in gh_stub.inputs if "POST" in call["args"]]
    assert "_Image left out: AC1: the rejection banner (`claim-1.png`)._" in call["input"]["body"]
    assert result.json["dropped"][0]["reason"].startswith("gh could not upload them")


def test_a_pull_request_with_no_ticket_gets_the_proof_and_nothing_is_mirrored(
    run_cli, gh_stub, proof_dir, sdlc_home
):
    gh_stub.route(
        "pr comment 77 acme/billing-app",
        {"stdout": "https://github.com/acme/billing-app/pull/77#issuecomment-905\n"},
    )

    result = run_cli(
        "proof", "post", "--pr", "acme/billing-app#77", "--dir", str(proof_dir())
    )

    assert result.code == 0, result.err
    [sent] = gh_stub.sent
    assert sent["args"][:3] == ["pr", "comment", "77"]
    assert sent["attached"] == ["./claim-1.png#AC1: the rejection banner"]
    assert result.json["comment"] == {
        "id": 905,
        "url": "https://github.com/acme/billing-app/pull/77#issuecomment-905",
    }
    assert "proofs" not in result.json
    assert not sdlc_home.exists() or not any(sdlc_home.rglob("proofs"))


def test_a_ticket_and_a_pull_request_together_are_refused(
    run_cli, mirrored_with_plan, gh_stub, proof_dir
):
    result = run_cli(
        "proof", "post", "github:1234", "--pr", "acme/billing-app#77",
        "--dir", str(proof_dir()),
    )

    assert result.code != 0
    assert gh_stub.sent == []


ADO_ITEM = "https://dev.azure.com/acme/_apis/wit/workItems/1234"
ADO_COMMENTS = "https://dev.azure.com/acme/billing-app/_apis/wit/workItems/1234/comments"
ATTACHMENTS = "https://dev.azure.com/acme/billing-app/_apis/wit/attachments"
ADO_BOTH = ["--coordinate", "organization=acme", "--coordinate", "project=billing-app"]
UPLOADED = f"{ATTACHMENTS}/5f3c?fileName=claim-1.png"


def url_and_method(call: dict) -> tuple[str, str]:
    args = call["args"]
    return args[args.index("--method") + 1], args[args.index("--url") + 1]


@pytest.fixture
def ado_with_plan(run_cli, bound, stub_work_item, az_stub):
    """A mirrored work item that already has its plan comment, at an unmoved rev."""
    stub_work_item(
        comments=[
            {"id": 500, "text": "sdlc-plan\n\nNo plan yet.\n", "createdBy": {"displayName": "Pablo"}}
        ]
    )
    az_stub.respond(f"{ADO_ITEM}?fields=System.Rev", {"rev": 7})
    assert run_cli("fetch", "ado:1234", *ADO_BOTH).code == 0
    az_stub.respond(f"{ADO_COMMENTS}?format=markdown", {"id": 502, "version": 1})
    return az_stub


def test_azure_devops_images_are_uploaded_and_shown_inline_in_one_markdown_comment(
    run_cli, ado_with_plan, proof_dir
):
    az_stub = ado_with_plan
    az_stub.respond(f"{ATTACHMENTS}?fileName=claim-1.png", {"id": "5f3c", "url": UPLOADED})

    result = run_cli("proof", "post", "ado:1234", *ADO_BOTH, "--dir", str(proof_dir()))

    assert result.code == 0, result.err
    [upload] = az_stub.uploads
    assert upload["url"] == ATTACHMENTS
    assert "fileName=claim-1.png" in upload["query"]
    assert upload["bytes"] == PNG
    assert "Authorization: Bearer stub-token" in upload["headers"]
    assert "Content-Type: application/octet-stream" in upload["headers"]
    assert not any("stub-token" in " ".join(call) for call in az_stub.calls)
    [sent] = az_stub.inputs
    assert url_and_method(sent) == ("post", ADO_COMMENTS)
    assert "format=markdown" in sent["args"]
    assert sent["input"] == {
        "text": posted().replace("./claim-1.png", UPLOADED)
    }
    assert not az_stub.asked_for("--method patch")
    assert result.json["comment"] == {"id": 502}
    assert result.json["attached"] == ["claim-1.png"]


WITH_DETAILS = (
    "✅ 1 proved — local @ app@8b6f2655\n\n"
    "**AC1** Expired invitations are rejected.\n\n"
    "<details>\n<summary>Details</summary>\n\n"
    "| Claim | Verdict | Tier |\n| ----- | ------- | ---- |\n| AC1 | Proved | T2 |\n\n"
    "</details>\n"
)
AS_HEADING = (
    "✅ 1 proved — local @ app@8b6f2655\n\n"
    "**AC1** Expired invitations are rejected.\n\n"
    "#### Details\n\n"
    "| Claim | Verdict | Tier |\n| ----- | ------- | ---- |\n| AC1 | Proved | T2 |\n"
)


def test_azure_devops_gets_the_details_block_as_a_plain_heading(
    run_cli, ado_with_plan, proof_dir
):
    directory = proof_dir(text=posted(WITH_DETAILS), images=())

    result = run_cli("proof", "post", "ado:1234", *ADO_BOTH, "--dir", str(directory))

    assert result.code == 0, result.err
    [sent] = ado_with_plan.inputs
    assert sent["input"] == {"text": posted(AS_HEADING)}


def test_github_keeps_the_details_block_as_written(
    run_cli, mirrored_with_plan, gh_stub, proof_dir
):
    directory = proof_dir(text=posted(WITH_DETAILS), images=())
    gh_stub.respond_writing(
        f"POST {BASE}/comments", f"{BASE}/comments", comment(902, posted(WITH_DETAILS))
    )

    result = run_cli("proof", "post", "github:1234", "--dir", str(directory))

    assert result.code == 0, result.err
    [call] = [call for call in gh_stub.inputs if "POST" in call["args"]]
    assert call["input"] == {"body": posted(WITH_DETAILS)}


def test_an_azure_devops_upload_that_fails_names_the_image_left_out_and_posts_the_rest(
    run_cli, ado_with_plan, proof_dir
):
    az_stub = ado_with_plan
    az_stub.fail(f"{ATTACHMENTS}?fileName=claim-1.png", "VS403411: attachment too large")

    result = run_cli("proof", "post", "ado:1234", *ADO_BOTH, "--dir", str(proof_dir()))

    assert result.code == 0, result.err
    [sent] = az_stub.inputs
    assert "_Image left out: AC1: the rejection banner (`claim-1.png`)._" in sent["input"]["text"]
    assert "VS403411" in sent["input"]["text"]
    assert result.json["attached"] == []
    [dropped] = result.json["dropped"]
    assert dropped["name"] == "claim-1.png"
    assert dropped["reason"].startswith("Azure DevOps refused the upload")


LOCAL = "acme/billing-app/local:retry-exports"


@pytest.fixture
def local_ticket(make_ticket):
    directory = make_ticket("acme", "billing-app", "local", "retry-exports")
    (directory / "ticket.json").write_text(
        '{"source": "local", "id": "retry-exports", "type": "user-story"}', encoding="utf-8"
    )
    (directory / "raw").mkdir()
    (directory / "raw" / "ticket.md").write_text("# Retry exports\n", encoding="utf-8")
    return directory


def test_a_local_ticket_keeps_the_proof_in_its_proofs_folder_with_its_images(
    run_cli, local_ticket, gh_stub, az_stub, proof_dir
):
    result = run_cli("proof", "post", LOCAL, "--dir", str(proof_dir()))

    assert result.code == 0, result.err
    written = local_ticket / "proofs" / f"{NAME}.md"
    assert written.read_text(encoding="utf-8") == PROOF.replace(
        "./claim-1.png", f"{NAME}/claim-1.png"
    )
    assert (local_ticket / "proofs" / NAME / "claim-1.png").read_bytes() == PNG
    assert result.json["attached"] == ["claim-1.png"]
    assert gh_stub.calls == []
    assert az_stub.calls == []


def test_a_local_proof_already_kept_is_refused_and_never_overwritten(
    run_cli, local_ticket, proof_dir
):
    directory = proof_dir()
    assert run_cli("proof", "post", LOCAL, "--dir", str(directory)).code == 0
    kept = local_ticket / "proofs" / f"{NAME}.md"
    kept.write_text("kept as it was\n", encoding="utf-8")

    result = run_cli("proof", "post", LOCAL, "--dir", str(directory))

    assert result.code != 0
    assert "posted once" in result.err
    assert kept.read_text(encoding="utf-8") == "kept as it was\n"


@pytest.mark.parametrize(
    ("images", "references", "refusal"),
    [
        (("claim-1.png",), ["../claim-1.png"], "outside"),
        (("a/x.png", "b/x.png"), ["./a/x.png", "./b/x.png"], "x.png"),
    ],
)
def test_an_image_outside_the_directory_or_sharing_a_name_is_refused_before_any_write(
    run_cli, mirrored_with_plan, gh_stub, tmp_path, images, references, refusal
):
    directory = tmp_path / "proof"
    (directory / "a").mkdir(parents=True)
    (directory / "b").mkdir()
    for image in images:
        (directory / image).write_bytes(PNG)
    (tmp_path / "claim-1.png").write_bytes(PNG)
    lines = "".join(f"![shot]({reference})\n" for reference in references)
    headline = "✅ 1 proved — QA @ api@8b6f2655\n\n"
    (directory / "comment.md").write_text(posted(headline + lines), encoding="utf-8")

    result = run_cli("proof", "post", "github:1234", "--dir", str(directory))

    assert result.code != 0
    assert refusal in result.err
    assert gh_stub.sent == []
