"""The optional `connections` registry in `namespace.json` and `product.json`, validated through `resolve`."""

import pytest

REGISTRY = [{"profile": "qa"}, {"profile": "edx-prod", "production": True}]
REFERENCE = "acme/billing-app/local:fix-it"


@pytest.mark.parametrize(
    "relative", ["acme/namespace.json", "acme/billing-app/product.json"]
)
def test_a_registry_in_either_level_appears_in_the_effective_config(
    run_cli, write_config, relative
):
    write_config("acme/billing-app/product.json", {})
    write_config(relative, {"connections": REGISTRY})

    result = run_cli("resolve", REFERENCE)

    assert result.code == 0, result.err
    assert result.json["config"]["connections"] == REGISTRY


def test_no_registry_at_all_is_valid(run_cli, write_config):
    write_config("acme/billing-app/product.json", {})

    result = run_cli("resolve", REFERENCE)

    assert result.code == 0, result.err
    assert "connections" not in result.json["config"]


@pytest.mark.parametrize(
    ("content", "problem"),
    [
        ({"connections": "qa"}, "'connections' must be a list"),
        ({"connections": ["qa"]}, "each connection must be an object"),
        ({"connections": [{}]}, "every connection needs a 'profile'"),
        (
            {"connections": [{"profile": "Not A Slug"}]},
            "'Not A Slug' is not a valid profile name",
        ),
        (
            {"connections": [{"profile": "qa", "colour": "red"}]},
            "'colour' is not a connection key",
        ),
        (
            {"connections": [{"profile": "qa", "production": "yes"}]},
            "connection 'qa' needs a boolean 'production'",
        ),
        (
            {"connections": [{"profile": "qa"}, {"profile": "qa"}]},
            "connection 'qa' is listed twice",
        ),
    ],
)
def test_an_invalid_registry_is_an_error_naming_the_file(
    run_cli, write_config, content, problem
):
    path = write_config("acme/billing-app/product.json", content)

    result = run_cli("resolve", REFERENCE)

    assert result.code == 1
    assert str(path) in result.err
    assert problem in result.err


def test_the_machine_level_has_no_registry(run_cli, write_config):
    write_config("acme/billing-app/product.json", {})
    path = write_config("sdlc.json", {"connections": REGISTRY})

    result = run_cli("resolve", REFERENCE)

    assert result.code == 1
    assert str(path) in result.err
    assert "'connections' is not a sdlc setting" in result.err


@pytest.mark.parametrize(
    "relative", ["acme/namespace.json", "acme/billing-app/product.json"]
)
def test_a_registry_entry_cannot_name_an_environment(run_cli, write_config, relative):
    write_config("acme/billing-app/product.json", {"environments": ["acme-qa"]})
    path = write_config(
        relative,
        {
            "environments": ["acme-qa"],
            "connections": [{"profile": "qa-db", "environment": "acme-qa"}],
        }
        if relative.endswith("product.json")
        else {"connections": [{"profile": "qa-db", "environment": "acme-qa"}]},
    )

    result = run_cli("resolve", REFERENCE)

    assert result.code == 1
    assert str(path) in result.err
    assert "'environment' is not a connection key (production, profile)" in result.err


def test_a_product_registry_replaces_the_namespace_one(run_cli, write_config):
    write_config("acme/namespace.json", {"connections": [{"profile": "a"}]})
    write_config("acme/billing-app/product.json", {"connections": [{"profile": "b"}]})

    config = run_cli("resolve", REFERENCE).json["config"]

    assert config["connections"] == [{"profile": "b"}]


def test_an_empty_product_registry_clears_the_namespace_one(run_cli, write_config):
    write_config("acme/namespace.json", {"connections": [{"profile": "a"}]})
    write_config("acme/billing-app/product.json", {"connections": []})

    config = run_cli("resolve", REFERENCE).json["config"]

    assert config["connections"] == []


def test_a_product_without_a_registry_inherits_the_namespace_one(run_cli, write_config):
    write_config("acme/namespace.json", {"connections": [{"profile": "a"}]})
    write_config("acme/billing-app/product.json", {})

    config = run_cli("resolve", REFERENCE).json["config"]

    assert config["connections"] == [{"profile": "a"}]


PRODUCT_WITH_REGISTRY = {
    "connections": [
        {"profile": "qa-db"},
        {"profile": "plain", "production": True},
        {"profile": "flagged", "production": False},
        {"profile": "ghost"},
    ],
}


def listed(run_cli, *argv):
    result = run_cli("connection", "list", *argv)
    assert result.code == 0, result.err
    return {entry["profile"]: entry for entry in result.json["connections"]}


def test_list_applies_the_registry_when_given_a_context(
    run_cli, write_config, write_profile
):
    write_config("acme/billing-app/product.json", PRODUCT_WITH_REGISTRY)
    write_profile("qa-db")
    write_profile("plain")
    write_profile("flagged", production=True)
    write_profile("unlisted")

    entries = listed(run_cli, "--context", "acme/billing-app")

    assert {
        name: (entry["production"], entry["production_source"])
        for name, entry in entries.items()
    } == {
        "qa-db": (False, "name"),
        "plain": (True, "registry"),
        "flagged": (True, "descriptor"),
        "unlisted": (True, "default"),
        "ghost": (True, "default"),
    }
    assert entries["qa-db"]["registered"] is True
    assert entries["ghost"]["registered"] is True
    assert entries["ghost"]["defined"] is False
    assert entries["ghost"]["directory"] is None
    assert entries["unlisted"]["registered"] is False
    assert entries["unlisted"]["defined"] is True


def test_list_ignores_the_registry_without_a_context(
    run_cli, write_config, write_profile
):
    write_config("acme/billing-app/product.json", PRODUCT_WITH_REGISTRY)
    write_profile("qa-db")

    entries = listed(run_cli)

    assert list(entries) == ["qa-db"]
    assert entries["qa-db"]["production"] is False
    assert entries["qa-db"]["production_source"] == "name"
    assert entries["qa-db"]["registered"] is False


def test_a_product_sees_the_members_of_the_environments_it_names(
    run_cli, write_config, write_profile, write_environment
):
    write_environment(
        "acme-live", {"production": True, "connections": ["acme-api", "acme-db"]}
    )
    write_config(
        "acme/billing-app/product.json",
        {
            "environments": ["acme-live"],
            "connections": [{"profile": "acme-db", "production": False}],
        },
    )
    write_profile("acme-api", production=False)
    write_profile("acme-db")

    entries = listed(run_cli, "--context", "acme/billing-app")

    for name in ("acme-api", "acme-db"):
        assert entries[name]["registered"] is True
        assert entries[name]["environment"] == "acme-live"
        assert (entries[name]["production"], entries[name]["production_source"]) == (
            True,
            "environment",
        )


def test_a_product_not_naming_the_environment_sees_its_members_unregistered(
    run_cli, write_config, write_profile, write_environment
):
    write_environment(
        "acme-sandbox", {"production": False, "connections": ["acme-prod-api"]}
    )
    write_config("acme/ledger/product.json", {})
    write_profile("acme-prod-api")

    for argv in (("--context", "acme/ledger"), ()):
        entry = listed(run_cli, *argv)["acme-prod-api"]

        assert entry["registered"] is False
        assert entry["environment"] == "acme-sandbox"
        assert (entry["production"], entry["production_source"]) == (
            False,
            "environment",
        )
