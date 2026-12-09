"""The `connection` verb: connection directories in the connections home, listed and checked through the command line."""

import zipfile
from pathlib import Path

import pytest


def problems_of(result, profile="qa"):
    [report] = [r for r in result.json["profiles"] if r["profile"] == profile]
    return report["problems"]


def test_list_shows_a_connection_without_any_of_its_secrets(run_cli, write_profile):
    write_profile("qa", "TOKEN=abc123456\n")

    result = run_cli("connection", "list")

    assert result.code == 0, result.err
    connections = result.json["connections"]
    assert [(entry["profile"], entry["kind"]) for entry in connections] == [
        ("qa", "rest")
    ]
    assert "abc123456" not in result.out + result.err


def test_list_is_empty_when_there_is_no_connections_home(run_cli):
    result = run_cli("connection", "list")

    assert result.code == 0, result.err
    assert result.json["connections"] == []


def test_list_shows_the_specs_the_keywords_and_the_public_values(
    run_cli, write_profile
):
    write_profile(
        "qa",
        "CLIENT_SECRET=abc123456\n",
        specs=["https://docs.example.com/openapi.json", "auth.yaml"],
        keywords=["billing", "invoices"],
        public={"BASE_URL": "https://api.example.com/v1", "SCOPE": "openid profile"},
    )

    result = run_cli("connection", "list")

    [entry] = result.json["connections"]
    assert entry["specs"] == ["https://docs.example.com/openapi.json", "auth.yaml"]
    assert entry["keywords"] == ["billing", "invoices"]
    assert entry["public"] == {
        "BASE_URL": "https://api.example.com/v1",
        "SCOPE": "openid profile",
    }
    assert "abc123456" not in result.out + result.err


def test_list_shows_the_directory_and_whether_there_are_instructions(
    run_cli, write_profile
):
    with_notes = write_profile("qa", instructions="Lists answer {count, data[]}.\n")
    write_profile("dev")

    result = run_cli("connection", "list")

    entries = {entry["profile"]: entry for entry in result.json["connections"]}
    assert entries["qa"]["directory"] == str(with_notes)
    assert entries["qa"]["defined"] is True
    assert entries["qa"]["instructions"] is True
    assert entries["dev"]["instructions"] is False
    assert entries["dev"]["specs"] == []
    assert entries["dev"]["keywords"] == []


def test_loose_files_and_dot_directories_in_the_home_are_not_connections(
    run_cli, write_profile, sdlc_home
):
    home = sdlc_home / ".connections"
    write_profile("qa")
    (home / "old.md").write_text('+++\nkind = "rest"\n+++\n', encoding="utf-8")
    (home / "old.env").write_text("TOKEN=abc123456\n", encoding="utf-8")
    (home / ".git").mkdir()

    listed = run_cli("connection", "list")
    checked = run_cli("connection", "check")

    assert [entry["profile"] for entry in listed.json["connections"]] == ["qa"]
    assert checked.code == 0, checked.err
    assert [report["profile"] for report in checked.json["profiles"]] == ["qa"]


def test_list_does_not_read_the_secrets_file(run_cli, write_profile):
    write_profile("qa", "this is not an assignment\nTOKEN=tok-${MISSING_VARIABLE}\n")

    result = run_cli("connection", "list")

    assert result.code == 0, result.err
    assert [entry["profile"] for entry in result.json["connections"]] == ["qa"]


def test_a_secrets_file_with_no_descriptor_is_not_a_connection(run_cli, write_profile):
    write_profile("old", "TOKEN=abc123456\n", descriptor=False)

    result = run_cli("connection", "list")

    assert result.json["connections"] == []


def test_check_reports_a_valid_connection_by_key_names_alone(run_cli, write_profile):
    write_profile("qa", "TOKEN=abc123456\n")

    result = run_cli("connection", "check")

    assert result.code == 0, result.err
    assert result.json["ok"] is True
    [report] = result.json["profiles"]
    assert report["profile"] == "qa"
    assert report["problems"] == []
    assert report["keys"] == ["TOKEN"]
    assert "abc123456" not in result.out + result.err


def test_check_shows_the_public_values_beside_the_secret_key_names(
    run_cli, write_profile
):
    write_profile(
        "qa",
        "CLIENT_SECRET=abc123456\n",
        public={"TOKEN_URL": "https://login.example.com/token/"},
    )

    result = run_cli("connection", "check")

    assert result.code == 0, result.err
    [report] = result.json["profiles"]
    assert report["keys"] == ["CLIENT_SECRET"]
    assert report["public"] == {"TOKEN_URL": "https://login.example.com/token/"}
    assert "abc123456" not in result.out + result.err


def test_a_connection_needs_no_secrets_file(run_cli, write_profile):
    write_profile("qa", public={"BASE_URL": "https://api.example.com"})

    result = run_cli("connection", "check")

    assert result.code == 0, result.err
    [report] = result.json["profiles"]
    assert report["keys"] == []


def test_check_names_a_connection_that_names_no_surface(run_cli, write_profile):
    write_profile("qa", "TOKEN=abc123456\n", kind=None)

    result = run_cli("connection", "check")

    assert result.code == 1
    assert problems_of(result) == [
        "surface is missing from qa/connection.json: name the surface it reaches"
    ]


def test_check_names_a_surface_that_does_not_exist(run_cli, write_profile):
    write_profile("qa", "TOKEN=abc123456\n", kind=None, extra={"surface": "billing"})

    result = run_cli("connection", "check")

    assert result.code == 1
    assert problems_of(result) == ["surface 'billing' does not exist"]


@pytest.mark.parametrize(
    ("key", "value"),
    [("kind", "rest"), ("specs", ["https://docs.example.com/openapi.json"])],
)
def test_check_names_a_surface_key_left_on_a_connection(
    run_cli, write_profile, key, value
):
    write_profile("qa", "TOKEN=abc123456\n", extra={key: value})

    result = run_cli("connection", "check")

    assert result.code == 1
    [problem] = problems_of(result)
    assert problem.startswith(f"'{key}' is not a connection.json key")


def test_check_names_a_descriptor_key_it_does_not_know(run_cli, write_profile):
    write_profile("qa", extra={"colour": "red"})

    result = run_cli("connection", "check")

    assert result.code == 1
    [problem] = problems_of(result)
    assert "colour" in problem


def test_check_names_a_descriptor_that_is_not_valid_json(run_cli, write_profile):
    write_profile("qa", "TOKEN=abc123456\n", raw='{"kind": "rest",')

    result = run_cli("connection", "check")

    assert result.code == 1
    [problem] = problems_of(result)
    assert "JSON" in problem
    assert "abc123456" not in result.out + result.err


def test_check_names_a_descriptor_that_is_not_an_object(run_cli, write_profile):
    write_profile("qa", raw='["rest"]')

    result = run_cli("connection", "check")

    assert result.code == 1
    [problem] = problems_of(result)
    assert "object" in problem


def test_check_names_a_reference_to_an_undefined_variable_without_any_value(
    run_cli, write_profile
):
    write_profile("qa", "TOKEN=tok-${MISSING_VARIABLE}-end\n")

    result = run_cli("connection", "check")

    assert result.code == 1
    [problem] = problems_of(result)
    assert "TOKEN" in problem
    assert "MISSING_VARIABLE" in problem
    assert "tok-" not in result.out + result.err


def test_check_names_the_line_that_is_not_an_assignment(run_cli, write_profile):
    write_profile("qa", "this is not an assignment\n")

    result = run_cli("connection", "check")

    assert result.code == 1
    [problem] = problems_of(result)
    assert "line 1" in problem
    assert "this is not" not in result.out + result.err


def test_check_resolves_a_reference_from_the_process_environment(
    run_cli, write_profile
):
    write_profile("qa", "TOKEN=tok-${SCRATCH_SECRET}\n")

    result = run_cli("connection", "check", env={"SCRATCH_SECRET": "abcd1234"})

    assert result.code == 0, result.err
    assert problems_of(result) == []
    assert "abcd1234" not in result.out + result.err


def test_check_resolves_a_reference_to_an_earlier_key_of_the_same_file(
    run_cli, write_profile
):
    write_profile("qa", "BASE=base-value\nURL=${BASE}/v1\n")

    result = run_cli("connection", "check")

    assert result.code == 0, result.err
    assert problems_of(result) == []


def test_a_reference_to_a_later_key_is_not_defined_yet(run_cli, write_profile):
    write_profile("qa", "URL=${BASE}/v1\nBASE=base-value\n")

    result = run_cli("connection", "check")

    assert result.code == 1
    assert "BASE" in problems_of(result)[0]


def test_check_lists_the_keys_of_the_referenced_env_file(
    run_cli, write_profile, sdlc_home, tmp_path
):
    project_env = tmp_path / "project.env"
    project_env.write_text("API_KEY=key-value-1\nTOKEN=from-file\n", encoding="utf-8")
    write_profile("absolute", "TOKEN=own-token\n", env_file=project_env)
    relative = write_profile("relative", env_file="refs/relative.env")
    (relative / "refs").mkdir()
    (relative / "refs" / "relative.env").write_text(
        "DB_PASSWORD=pw-value-1\n", encoding="utf-8"
    )

    result = run_cli("connection", "check")

    assert result.code == 0, result.err
    reports = {report["profile"]: report for report in result.json["profiles"]}
    assert reports["absolute"]["keys"] == ["TOKEN", "API_KEY"]
    assert reports["relative"]["keys"] == ["DB_PASSWORD"]
    assert "key-value-1" not in result.out + result.err
    assert "pw-value-1" not in result.out + result.err


def test_check_names_a_referenced_env_file_that_is_missing(run_cli, write_profile):
    write_profile("qa", env_file="nowhere/project.env")

    result = run_cli("connection", "check")

    assert result.code == 1
    [problem] = problems_of(result)
    assert "nowhere" in problem
    assert "project.env" in problem


def test_check_warns_that_a_short_value_will_not_be_masked(run_cli, write_profile):
    write_profile("qa", "PIN=12\n")

    result = run_cli("connection", "check")

    assert result.code == 0, result.err
    report = result.json["profiles"][0]
    assert report["ok"] is True
    [warning] = report["warnings"]
    assert "PIN" in warning
    assert "12" not in warning


@pytest.mark.parametrize(
    ("profile", "production", "source"),
    [
        ("edx-prod", True, "name"),
        ("edgraph-prod-usc", True, "name"),
        ("dev-prod-mirror", True, "name"),
        ("production", True, "name"),
        ("edx-preprod", False, "name"),
        ("edx-pre-prod", False, "name"),
        ("qa", False, "name"),
        ("localhost", False, "name"),
        ("edx-int", False, "name"),
        ("acme", True, "default"),
    ],
)
def test_list_marks_production_by_the_connection_name(
    run_cli, write_profile, profile, production, source
):
    write_profile(profile)

    result = run_cli("connection", "list")

    [entry] = result.json["connections"]
    assert entry["production"] is production
    assert entry["production_source"] == source


@pytest.mark.parametrize(
    ("profile", "flag", "production"),
    [
        ("qa", True, True),
        ("acme", False, False),
    ],
)
def test_the_descriptor_flag_beats_the_name(
    run_cli, write_profile, profile, flag, production
):
    write_profile(profile, production=flag)

    result = run_cli("connection", "list")

    [entry] = result.json["connections"]
    assert entry["production"] is production
    assert entry["production_source"] == "descriptor"


def test_an_unreadable_production_flag_is_production_and_check_names_it(
    run_cli, write_profile
):
    write_profile("qa", production="maybe")

    listed = run_cli("connection", "list")
    checked = run_cli("connection", "check")

    [entry] = listed.json["connections"]
    assert entry["production"] is True
    assert checked.code == 1
    [problem] = problems_of(checked)
    assert "production" in problem
    assert "true or false" in problem


def test_check_names_instructions_over_the_line_cap(run_cli, write_profile):
    write_profile("qa", instructions="a note\n" * 201)

    result = run_cli("connection", "check")

    assert result.code == 1
    [problem] = problems_of(result)
    assert "instructions.md" in problem
    assert "200" in problem


def test_instructions_of_exactly_two_hundred_lines_are_within_the_cap(
    run_cli, write_profile
):
    write_profile("qa", instructions="a note\n" * 200)

    result = run_cli("connection", "check")

    assert result.code == 0, result.err
    assert problems_of(result) == []


@pytest.mark.parametrize(
    ("keywords", "valid"),
    [
        (["billing", "orders api"], True),
        ([], True),
        ("billing", False),
        (["billing", ""], False),
        (["billing", 3], False),
    ],
)
def test_check_accepts_keywords_only_as_a_list_of_non_empty_strings(
    run_cli, write_profile, keywords, valid
):
    write_profile("qa", keywords=keywords)

    result = run_cli("connection", "check")

    if valid:
        assert problems_of(result) == []
    else:
        [problem] = problems_of(result)
        assert "keywords" in problem


@pytest.mark.parametrize(
    "key", ["API_KEY", "CLIENT_SECRET", "DB_PASSWORD", "ACCESS_TOKEN", "TOKEN"]
)
def test_check_names_a_public_key_that_looks_like_a_secret(run_cli, write_profile, key):
    write_profile("qa", public={key: "value-that-would-be-shown"})

    result = run_cli("connection", "check")

    assert result.code == 1
    [problem] = problems_of(result)
    assert key in problem
    assert "value-that-would-be-shown" not in result.out + result.err


def test_list_withholds_the_value_of_a_public_key_that_looks_like_a_secret(
    run_cli, write_profile
):
    write_profile(
        "qa",
        public={
            "API_KEY": "value-that-would-be-shown",
            "BASE_URL": "https://api.example.com",
        },
    )

    result = run_cli("connection", "list")

    [entry] = result.json["connections"]
    assert entry["public"] == {"BASE_URL": "https://api.example.com"}
    assert "value-that-would-be-shown" not in result.out + result.err


@pytest.mark.parametrize("key", ["BASE_URL", "TOKEN_URL", "SCOPE", "TENANT"])
def test_check_accepts_a_public_key_that_names_an_endpoint_or_a_setting(
    run_cli, write_profile, key
):
    write_profile("qa", public={key: "https://login.example.com/token/"})

    result = run_cli("connection", "check")

    assert result.code == 0, result.err


def test_check_names_a_key_held_in_both_layers(run_cli, write_profile):
    write_profile(
        "qa", "BASE_URL=https://secret.example.com\n", public={"BASE_URL": "x"}
    )

    result = run_cli("connection", "check")

    assert result.code == 1
    [problem] = problems_of(result)
    assert "BASE_URL" in problem
    assert "secret.example.com" not in result.out + result.err


def test_check_names_a_directory_that_has_no_descriptor(run_cli, write_profile):
    write_profile("old", "TOKEN=abc123456\n", instructions="notes\n", descriptor=False)

    result = run_cli("connection", "check")

    assert result.code == 1
    [problem] = problems_of(result, "old")
    assert "old/connection.json" in problem
    assert "abc123456" not in result.out + result.err


def test_check_names_a_directory_whose_name_is_not_a_profile_name(
    run_cli, write_profile
):
    write_profile("Not Valid")

    result = run_cli("connection", "check")

    assert result.code == 1
    assert "profile name" in problems_of(result, "Not Valid")[0]


def test_the_connections_home_never_reaches_an_export_or_a_namespace_listing(
    run_cli, write_profile, write_config, make_ticket, tmp_path: Path
):
    write_config("acme/namespace.json", {"sources": {"github": {"owner": "acme"}}})
    write_config(
        "acme/billing-app/product.json",
        {"sources": {"github": {"repository": "billing-app"}}},
    )
    (make_ticket("acme", "billing-app", "github", "1234") / "ticket.json").write_text(
        "{}", encoding="utf-8"
    )
    write_profile("qa", "TOKEN=export-leak-canary\n", instructions="a note\n")

    exported = run_cli("archive", "export", cwd=tmp_path)
    listed = run_cli("archive", "export", ".connections", cwd=tmp_path)

    assert exported.code == 0, exported.err
    with zipfile.ZipFile(exported.json["archive"]) as archive:
        assert not [name for name in archive.namelist() if ".connections" in name]
        assert all(
            b"export-leak-canary" not in archive.read(name)
            for name in archive.namelist()
        )
    assert listed.code == 1
    assert "not a valid namespace name" in listed.err


def test_check_warns_about_a_short_connection_string_key_too(run_cli, write_profile):
    write_profile("qa", "CONNECTION_STRING=ab\n", kind="database")

    result = run_cli("connection", "check")

    assert result.code == 0, result.err
    [warning] = result.json["profiles"][0]["warnings"]
    assert "CONNECTION_STRING" in warning


def test_list_names_the_surface_and_matches_the_keywords_of_all_three_layers(
    run_cli, write_profile, write_surface, write_environment
):
    write_surface("billing-api", {"kind": "rest", "keywords": ["invoices", "billing"]})
    write_environment(
        "acme-qa", {"production": False, "connections": ["qa"], "keywords": ["acme qa"]}
    )
    write_profile("qa", surface="billing-api", keywords=["billing", "ledger"])

    result = run_cli("connection", "list")

    [entry] = result.json["connections"]
    assert entry["surface"] == "billing-api"
    assert entry["kind"] == "rest"
    assert entry["keywords"] == ["billing", "ledger", "invoices", "acme qa"]


def test_list_shows_no_kind_and_only_its_own_keywords_for_a_missing_surface(
    run_cli, write_profile
):
    write_profile("qa", kind=None, extra={"surface": "gone"}, keywords=["billing"])

    result = run_cli("connection", "list")

    [entry] = result.json["connections"]
    assert entry["surface"] == "gone"
    assert entry["kind"] is None
    assert entry["keywords"] == ["billing"]
