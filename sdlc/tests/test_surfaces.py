"""Surfaces: one directory per surface in `.surfaces/` of the SDLC home, read through `surface list` and `surface check`."""

import pytest

API = {
    "kind": "rest",
    "specs": ["https://acme.example/openapi.json"],
    "keywords": ["acme api"],
}


def surfaces(run_cli, *argv):
    result = run_cli("surface", "list", *argv)
    assert result.code == 0, result.err
    return result.json


def test_list_reports_a_surface_and_the_connections_naming_it(
    run_cli, write_surface, write_profile, sdlc_home
):
    directory = write_surface("acme-api", API, instructions="- Pages are 1-based.\n")
    write_profile("acme-dev-api", extra={"surface": "acme-api"}, kind=None)
    write_profile("acme-qa-api", extra={"surface": "acme-api"}, kind=None)
    write_profile("acme-dev-db", extra={"surface": "acme-db"}, kind=None)

    listing = surfaces(run_cli)

    assert listing["home"] == str(sdlc_home / ".surfaces")
    assert listing["surfaces"] == [
        {
            "name": "acme-api",
            "kind": "rest",
            "specs": ["https://acme.example/openapi.json"],
            "keywords": ["acme api"],
            "instructions": True,
            "directory": str(directory),
            "connections": ["acme-dev-api", "acme-qa-api"],
        }
    ]


def test_list_without_a_surfaces_home_lists_none(run_cli, sdlc_home):
    listing = surfaces(run_cli)

    assert listing == {"home": str(sdlc_home / ".surfaces"), "surfaces": []}


def checked(run_cli):
    result = run_cli("surface", "check")
    return result, {report["name"]: report for report in result.json["surfaces"]}


def test_check_passes_a_valid_surface_that_a_connection_names(
    run_cli, write_surface, write_profile
):
    write_surface("acme-api", API)
    write_profile("acme-dev-api", extra={"surface": "acme-api"}, kind=None)

    result, reports = checked(run_cli)

    assert result.code == 0, result.out
    assert result.json["ok"] is True
    assert reports["acme-api"] == {
        "name": "acme-api",
        "ok": True,
        "problems": [],
        "warnings": [],
    }


@pytest.mark.parametrize(
    ("descriptor", "problem"),
    [
        (None, "acme-api/surface.json is missing"),
        ("{not json", "acme-api/surface.json is not valid JSON"),
        ("[]", "acme-api/surface.json must hold a JSON object"),
        ({}, "'kind' is required, a non-empty string"),
        ({"kind": ""}, "'kind' is required, a non-empty string"),
        (
            {"kind": "rest", "production": False},
            "'production' is not a surface key (keywords, kind, specs)",
        ),
        (
            {"kind": "rest", "keywords": "acme"},
            "'keywords' must be a list of non-empty strings",
        ),
        (
            {"kind": "rest", "specs": [""]},
            "'specs' must be a list of non-empty strings",
        ),
        (
            {"kind": "rest", "specs": ["http://acme.example/openapi.json"]},
            "spec http://acme.example/openapi.json must be an https:// URL or a path to a file",
        ),
    ],
)
def test_check_names_each_problem_of_a_surface(
    run_cli, write_surface, write_profile, descriptor, problem
):
    write_surface("acme-api", descriptor)
    write_profile("acme-dev-api", extra={"surface": "acme-api"}, kind=None)

    result, reports = checked(run_cli)

    assert result.code == 1
    assert reports["acme-api"]["problems"] == [problem]


def test_check_names_a_directory_whose_name_is_not_a_profile_name(
    run_cli, write_surface
):
    write_surface("Acme API", {"kind": "rest"})

    result, reports = checked(run_cli)

    assert result.code == 1
    assert "not a valid surface name" in reports["Acme API"]["problems"][0]


def test_check_names_instructions_over_the_line_cap(
    run_cli, write_surface, write_profile
):
    write_surface("acme-api", API, instructions="a note\n" * 201)
    write_profile("acme-dev-api", extra={"surface": "acme-api"}, kind=None)

    result, reports = checked(run_cli)

    assert result.code == 1
    assert reports["acme-api"]["problems"] == [
        "acme-api/instructions.md has 201 lines, over the 200-line cap"
    ]


def test_check_accepts_specs_as_urls_and_paths(
    run_cli, write_surface, write_profile, tmp_path
):
    absolute = tmp_path / "openapi.json"
    absolute.write_text("{}", encoding="utf-8")
    directory = write_surface(
        "acme-api",
        {
            "kind": "rest",
            "specs": ["https://acme.example/openapi.json", str(absolute), "auth.json"],
        },
    )
    (directory / "auth.json").write_text("{}", encoding="utf-8")
    write_profile("acme-dev-api", extra={"surface": "acme-api"}, kind=None)

    result, reports = checked(run_cli)

    assert result.code == 0, result.out
    assert reports["acme-api"]["warnings"] == []


def test_check_warns_about_an_unused_surface_and_a_missing_local_spec(
    run_cli, write_surface
):
    write_surface("acme-api", {"kind": "rest", "specs": ["specs/openapi.json"]})

    result, reports = checked(run_cli)

    assert result.code == 0, result.out
    assert reports["acme-api"]["problems"] == []
    assert reports["acme-api"]["warnings"] == [
        "spec specs/openapi.json does not exist on this machine",
        "no connection names this surface",
    ]
