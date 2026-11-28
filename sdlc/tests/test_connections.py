"""The `connection` verb: connections in the connections home, listed and checked through the command line."""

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


def test_list_shows_the_spec_and_the_public_values(run_cli, write_profile):
    write_profile(
        "qa",
        "CLIENT_SECRET=abc123456\n",
        spec="https://docs.example.com/openapi.json",
        public={"BASE_URL": "https://api.example.com/v1", "SCOPE": "openid profile"},
    )

    result = run_cli("connection", "list")

    [entry] = result.json["connections"]
    assert entry["spec"] == "https://docs.example.com/openapi.json"
    assert entry["public"] == {
        "BASE_URL": "https://api.example.com/v1",
        "SCOPE": "openid profile",
    }
    assert "abc123456" not in result.out + result.err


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


def test_check_names_a_missing_kind(run_cli, write_profile):
    write_profile("qa", "TOKEN=abc123456\n", kind=None)

    result = run_cli("connection", "check")

    assert result.code == 1
    assert any("kind" in problem for problem in problems_of(result))


def test_check_names_a_front_matter_key_it_does_not_know(run_cli, write_profile):
    write_profile("qa", front='kind = "rest"\ncolour = "red"')

    result = run_cli("connection", "check")

    assert result.code == 1
    [problem] = problems_of(result)
    assert "colour" in problem


def test_check_names_front_matter_that_is_not_valid_toml(run_cli, write_profile):
    write_profile("qa", "TOKEN=abc123456\n", front='kind = "rest\nthis is not toml')

    result = run_cli("connection", "check")

    assert result.code == 1
    [problem] = problems_of(result)
    assert "TOML" in problem
    assert "abc123456" not in result.out + result.err


def test_check_names_a_descriptor_with_no_front_matter(run_cli, sdlc_home):
    home = sdlc_home / ".connections"
    home.mkdir(parents=True)
    (home / "qa.md").write_text("just notes, no front matter\n", encoding="utf-8")

    result = run_cli("connection", "check")

    assert result.code == 1
    [problem] = problems_of(result)
    assert "+++" in problem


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
    nested = sdlc_home / ".connections" / "refs"
    nested.mkdir(parents=True)
    (nested / "relative.env").write_text("DB_PASSWORD=pw-value-1\n", encoding="utf-8")
    write_profile("absolute", "TOKEN=own-token\n", env_file=project_env)
    write_profile("relative", env_file="refs/relative.env")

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
    write_profile("qa", front='kind = "rest"\nproduction = "maybe"')

    listed = run_cli("connection", "list")
    checked = run_cli("connection", "check")

    [entry] = listed.json["connections"]
    assert entry["production"] is True
    assert checked.code == 1
    [problem] = problems_of(checked)
    assert "production" in problem
    assert "true or false" in problem


def test_check_names_a_descriptor_over_the_line_cap(run_cli, write_profile):
    write_profile("qa", body="a note\n" * 50)

    result = run_cli("connection", "check")

    assert result.code == 1
    [problem] = problems_of(result)
    assert "50" in problem
    assert "lines" in problem


def test_a_descriptor_of_exactly_fifty_lines_is_within_the_cap(run_cli, write_profile):
    # three lines of fence and kind, then 47 of notes
    write_profile("qa", body="a note\n" * 47)

    result = run_cli("connection", "check")

    assert result.code == 0, result.err
    assert problems_of(result) == []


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


@pytest.mark.parametrize(
    ("legacy", "replacement"),
    [
        ("CONNECTION_KIND=rest", "kind"),
        ("CONNECTION_PRODUCTION=true", "production"),
        ("CONNECTION_ENV_FILE=project.env", "env_file"),
    ],
)
def test_check_names_a_legacy_reserved_key_and_what_replaces_it(
    run_cli, write_profile, legacy, replacement
):
    write_profile("qa", f"{legacy}\nTOKEN=abc123456\n")

    result = run_cli("connection", "check")

    assert result.code == 1
    [problem] = problems_of(result)
    assert legacy.split("=")[0] in problem
    assert replacement in problem
    assert "qa.md" in problem


def test_check_names_a_secrets_file_that_has_no_descriptor(run_cli, write_profile):
    write_profile("old", "CONNECTION_KIND=rest\nTOKEN=abc123456\n", descriptor=False)

    result = run_cli("connection", "check")

    assert result.code == 1
    problems = problems_of(result, "old")
    assert any("old.md" in problem for problem in problems)
    assert any("CONNECTION_KIND" in problem for problem in problems)
    assert "abc123456" not in result.out + result.err


def test_check_names_a_descriptor_whose_file_name_is_not_a_profile_name(
    run_cli, sdlc_home
):
    home = sdlc_home / ".connections"
    home.mkdir(parents=True)
    (home / "Not Valid.md").write_text('+++\nkind = "rest"\n+++\n', encoding="utf-8")

    result = run_cli("connection", "check")

    assert result.code == 1
    assert "profile name" in problems_of(result, "Not Valid")[0]


@pytest.mark.parametrize(
    "spec", ["https://docs.example.com/openapi.json", "~/specs/api.yaml"]
)
def test_check_accepts_an_https_url_and_a_home_path_as_a_spec(
    run_cli, write_profile, spec
):
    write_profile("qa", spec=spec)

    result = run_cli("connection", "check")

    assert problems_of(result) == []


def test_check_warns_about_a_local_spec_that_does_not_exist_here(
    run_cli, write_profile, tmp_path
):
    write_profile("qa", spec=str(tmp_path / "missing" / "openapi.json"))

    result = run_cli("connection", "check")

    assert result.code == 0, result.err
    report = result.json["profiles"][0]
    assert report["problems"] == []
    [warning] = report["warnings"]
    assert "spec" in warning


def test_check_accepts_a_local_spec_that_exists(run_cli, write_profile, tmp_path):
    spec = tmp_path / "openapi.json"
    spec.write_text("{}", encoding="utf-8")
    write_profile("qa", spec=str(spec))

    result = run_cli("connection", "check")

    assert result.code == 0, result.err
    assert result.json["profiles"][0]["warnings"] == []


@pytest.mark.parametrize(
    "spec", ["http://docs.example.com/openapi.json", "specs/api.yaml"]
)
def test_check_names_a_spec_that_is_neither_https_nor_an_absolute_path(
    run_cli, write_profile, spec
):
    write_profile("qa", spec=spec)

    result = run_cli("connection", "check")

    assert result.code == 1
    [problem] = problems_of(result)
    assert "spec" in problem
    assert "https" in problem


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
    write_profile("qa", "TOKEN=export-leak-canary\n", body="a note\n")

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
