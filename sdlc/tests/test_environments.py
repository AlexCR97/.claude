"""Environments: one directory per environment in `.environments/` of the SDLC home, read through `environment list` and `environment check`."""

import pytest

DEV = {"production": False, "connections": ["acme-dev-api"], "keywords": ["acme"]}


def environments(run_cli, *argv):
    result = run_cli("environment", "list", *argv)
    assert result.code == 0, result.err
    return result.json


def test_list_reports_an_environment_and_the_products_naming_it(
    run_cli, write_config, write_environment, sdlc_home
):
    directory = write_environment(
        "acme-dev", DEV, instructions="- Test tenant: demo.\n"
    )
    write_config("acme/billing-app/product.json", {"environments": ["acme-dev"]})
    write_config("acme/ledger/product.json", {})

    listing = environments(run_cli)

    assert listing["home"] == str(sdlc_home / ".environments")
    assert [entry for entry in listing["environments"] if entry["name"] != "local"] == [
        {
            "name": "acme-dev",
            "production": False,
            "connections": ["acme-dev-api"],
            "keywords": ["acme"],
            "instructions": True,
            "directory": str(directory),
            "products": ["acme/billing-app"],
        }
    ]


def test_list_without_an_environments_home_lists_none(run_cli, sdlc_home):
    listing = environments(run_cli)

    assert listing == {
        "home": str(sdlc_home / ".environments"),
        "environments": [local_entry(sdlc_home)],
    }


def local_entry(sdlc_home, **overrides):
    return {
        "name": "local",
        "production": False,
        "connections": [],
        "keywords": [],
        "instructions": False,
        "directory": str(sdlc_home / ".environments" / "local"),
        "products": [],
        **overrides,
    }


def test_local_lists_its_members_and_instructions_when_it_has_a_directory(
    run_cli, write_environment, sdlc_home
):
    write_environment(
        "local", {"connections": ["acme-local-api"]}, instructions="- Run `make up`.\n"
    )

    listing = environments(run_cli)

    assert listing["environments"] == [
        local_entry(sdlc_home, connections=["acme-local-api"], instructions=True)
    ]


def checked(run_cli):
    result = run_cli("environment", "check")
    return result, {report["name"]: report for report in result.json["environments"]}


def test_check_passes_a_valid_environment(run_cli, write_environment, write_profile):
    write_environment("acme-dev", DEV)
    write_profile("acme-dev-api")

    result, reports = checked(run_cli)

    assert result.code == 0, result.out
    assert result.json["ok"] is True
    assert reports["acme-dev"] == {"name": "acme-dev", "ok": True, "problems": []}


@pytest.mark.parametrize(
    ("name", "descriptor", "problem"),
    [
        ("acme-dev", None, "acme-dev/environment.json is missing"),
        ("acme-dev", "{not json", "acme-dev/environment.json is not valid JSON"),
        ("acme-dev", [], "acme-dev/environment.json must hold a JSON object"),
        ("acme-dev", {"connections": []}, "'production' is required, a boolean"),
        (
            "acme-dev",
            {"production": "no", "connections": []},
            "'production' is required, a boolean",
        ),
        (
            "acme-dev",
            {"production": False, "url": "https://dev"},
            "'url' is not an environment key (connections, keywords, production)",
        ),
        (
            "acme-dev",
            {"production": False, "connections": "acme-dev-api"},
            "'connections' must be a list of profile names",
        ),
        (
            "acme-dev",
            {"production": False, "connections": ["Acme Dev API"]},
            "'connections' must be a list of profile names",
        ),
        (
            "acme-dev",
            {"production": False, "keywords": "acme"},
            "'keywords' must be a list of non-empty strings",
        ),
        (
            "Acme Dev",
            {"production": False},
            "'Acme Dev' is not a valid environment name",
        ),
    ],
)
def test_check_reports_a_malformed_environment(
    run_cli, write_environment, name, descriptor, problem
):
    write_environment(name, descriptor)

    result, reports = checked(run_cli)

    assert result.code == 1
    assert result.json["ok"] is False
    assert reports[name]["ok"] is False
    assert any(problem in found for found in reports[name]["problems"]), reports[name]


def test_check_reports_a_member_with_no_connection(run_cli, write_environment):
    write_environment("acme-dev", DEV)

    result, reports = checked(run_cli)

    assert result.code == 1
    assert reports["acme-dev"]["problems"] == [
        "member 'acme-dev-api' has no connection directory"
    ]


def test_check_reports_a_profile_in_two_environments(
    run_cli, write_environment, write_profile
):
    write_profile("acme-dev-api")
    write_environment("acme-dev", DEV)
    write_environment(
        "acme-sandbox", {"production": False, "connections": ["acme-dev-api"]}
    )

    result, reports = checked(run_cli)

    assert result.code == 1
    assert reports["acme-dev"]["problems"] == [
        "member 'acme-dev-api' also belongs to 'acme-sandbox'"
    ]
    assert reports["acme-sandbox"]["problems"] == [
        "member 'acme-dev-api' also belongs to 'acme-dev'"
    ]


def test_check_reports_a_product_naming_a_missing_environment(
    run_cli, write_config, write_environment, write_profile
):
    write_profile("acme-dev-api")
    write_environment("acme-dev", DEV)
    path = write_config(
        "acme/billing-app/product.json", {"environments": ["acme-dev", "acme-qa"]}
    )
    write_config("acme/ledger/product.json", {"environments": ["acme-dev"]})

    result = run_cli("environment", "check")

    assert result.code == 1
    assert result.json["ok"] is False
    assert result.json["products"] == [
        {
            "product": "acme/billing-app",
            "file": str(path),
            "ok": False,
            "problems": ["names environment 'acme-qa', which does not exist"],
        },
        {
            "product": "acme/ledger",
            "file": str(path.parent.parent / "ledger" / "product.json"),
            "ok": True,
            "problems": [],
        },
    ]


@pytest.mark.parametrize(
    "descriptor",
    [None, {"connections": []}, {"production": False}],
    ids=["instructions only", "no production", "not production"],
)
def test_check_passes_a_local_directory_that_is_not_production(
    run_cli, write_environment, descriptor
):
    write_environment("local", descriptor, instructions="- Run `make up`.\n")

    result, reports = checked(run_cli)

    assert result.code == 0, result.out
    assert reports["local"]["problems"] == []


def test_check_names_a_local_environment_marked_production(run_cli, write_environment):
    write_environment("local", {"production": True})

    result, reports = checked(run_cli)

    assert result.code == 1
    assert reports["local"]["problems"] == [
        "'local' is reserved for this machine and is never production"
    ]
