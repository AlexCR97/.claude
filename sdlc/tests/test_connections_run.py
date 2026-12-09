"""`connection run`: a child gets a profile's variables, and the caller never sees a value."""

import sys

import pytest

PYTHON = sys.executable


def run_child(run_cli, profile, code, *arguments, **options):
    return run_cli(
        "connection", "run", profile, "--", PYTHON, "-c", code, *arguments, **options
    )


def test_the_child_receives_the_values_and_the_caller_never_sees_them(
    run_cli, write_profile, tmp_path
):
    seen = tmp_path / "seen.txt"
    write_profile("qa", "TOKEN=s3cret-value\n")
    code = (
        "import os, sys\n"
        "value = os.environ['TOKEN']\n"
        "open(sys.argv[1], 'w').write(value)\n"
        "print(value)\n"
        "print(value, file=sys.stderr)\n"
    )

    result = run_child(run_cli, "qa", code, str(seen))

    assert result.code == 0, result.err
    assert seen.read_text(encoding="utf-8") == "s3cret-value"
    assert "s3cret-value" not in result.out + result.err
    envelope = result.json
    assert envelope["exit_code"] == 0
    assert envelope["stdout"].strip() == "***"
    assert envelope["stderr"].strip() == "***"


def test_public_values_reach_the_child_and_stay_readable_in_the_output(
    run_cli, write_profile
):
    write_profile(
        "qa",
        "TOKEN=s3cret-value\n",
        public={"BASE_URL": "https://api.example.com/v1", "SCOPE": "openid profile"},
    )
    code = (
        "import os\n"
        "print(os.environ['BASE_URL'])\n"
        "print(os.environ['SCOPE'])\n"
        "print(os.environ['TOKEN'])\n"
    )

    result = run_child(run_cli, "qa", code)

    assert result.code == 0, result.err
    assert result.json["stdout"].splitlines() == [
        "https://api.example.com/v1",
        "openid profile",
        "***",
    ]


def test_a_connection_with_no_secrets_file_still_runs(run_cli, write_profile):
    write_profile("qa", public={"BASE_URL": "https://api.example.com/v1"})

    result = run_child(run_cli, "qa", "import os; print(os.environ['BASE_URL'])")

    assert result.code == 0, result.err
    assert result.json["stdout"].strip() == "https://api.example.com/v1"


def test_the_descriptor_fields_are_not_variables_of_the_child(run_cli, write_profile):
    write_profile(
        "qa",
        "TOKEN=s3cret-value\n",
        specs=["https://docs.example.com/openapi.json"],
        keywords=["billing"],
        public={"BASE_URL": "https://api.example.com/v1"},
    )

    result = run_child(
        run_cli,
        "qa",
        "import os; print(sorted(k for k in ('KIND', 'SPECS', 'KEYWORDS', 'PRODUCTION', 'ENV_FILE') if k in os.environ))",
    )

    assert result.code == 0, result.err
    assert result.json["stdout"].strip() == "[]"


def test_a_failing_child_still_exits_zero_and_reports_its_own_code(
    run_cli, write_profile
):
    write_profile("qa", "TOKEN=s3cret-value\n")

    result = run_child(
        run_cli,
        "qa",
        "import os, sys; print(os.environ['TOKEN'], file=sys.stderr); sys.exit(3)",
    )

    assert result.code == 0, result.err
    envelope = result.json
    assert envelope["exit_code"] == 3
    assert envelope["stderr"].strip() == "***"


def test_values_reached_through_expansion_and_an_env_file_are_masked(
    run_cli, write_profile, tmp_path
):
    project_env = tmp_path / "project.env"
    project_env.write_text("API_KEY=file-key-9999\n", encoding="utf-8")
    write_profile(
        "qa",
        "BASE=base-value-1\nURL=https://${BASE}/v1\nTOKEN=tok-${SCRATCH_SECRET}\n",
        env_file=project_env,
    )
    code = (
        "import os\n"
        "for name in ('URL', 'API_KEY', 'TOKEN'):\n"
        "    print(os.environ[name])\n"
    )

    result = run_child(run_cli, "qa", code, env={"SCRATCH_SECRET": "abcd1234"})

    assert result.code == 0, result.err
    assert result.json["stdout"].split() == ["***", "***", "***"]
    assert "file-key-9999" not in result.out
    assert "abcd1234" not in result.out


def test_a_value_shorter_than_four_characters_reaches_the_child_but_is_not_masked(
    run_cli, write_profile
):
    write_profile("qa", "PIN=12\n")

    result = run_child(run_cli, "qa", "import os; print(os.environ['PIN'])")

    assert result.json["stdout"].strip() == "12"


def test_a_profile_with_problems_is_refused_and_the_child_does_not_run(
    run_cli, write_profile, tmp_path
):
    ran = tmp_path / "ran.txt"
    write_profile("qa", "TOKEN=tok-${MISSING_VARIABLE}\n")

    result = run_child(run_cli, "qa", "open(__import__('sys').argv[1], 'w')", str(ran))

    assert result.code == 1
    assert "connection check" in result.err
    assert not ran.exists()


def test_an_unknown_profile_is_an_error_naming_it(run_cli):
    result = run_cli("connection", "run", "nowhere", "--", PYTHON, "-c", "pass")

    assert result.code == 1
    assert "nowhere" in result.err


def touch_command(marker):
    return (PYTHON, "-c", "open(__import__('sys').argv[1], 'w')", str(marker))


def test_a_production_profile_is_refused_until_it_is_approved(
    run_cli, write_profile, tmp_path
):
    ran = tmp_path / "ran.txt"
    write_profile("edx-prod", "TOKEN=s3cret-value\n")

    refused = run_cli("connection", "run", "edx-prod", "--", *touch_command(ran))

    assert refused.code == 4
    assert "production" in refused.json["reason"]
    assert "s3cret-value" not in refused.out + refused.err
    assert not ran.exists()

    approved = run_cli(
        "connection", "run", "--approved", "edx-prod", "--", *touch_command(ran)
    )

    assert approved.code == 0, approved.err
    assert approved.json["production"] is True
    assert ran.exists()


def test_an_unrecognised_profile_name_is_treated_as_production(
    run_cli, write_profile, tmp_path
):
    ran = tmp_path / "ran.txt"
    write_profile("acme", "TOKEN=s3cret-value\n")

    result = run_cli("connection", "run", "acme", "--", *touch_command(ran))

    assert result.code == 4
    assert not ran.exists()


def test_a_non_production_profile_runs_without_approval(
    run_cli, write_profile, tmp_path
):
    ran = tmp_path / "ran.txt"
    write_profile("qa", "TOKEN=s3cret-value\n")

    result = run_cli("connection", "run", "qa", "--", *touch_command(ran))

    assert result.code == 0, result.err
    assert result.json["production"] is False
    assert ran.exists()


@pytest.mark.parametrize("context", [("--context", "acme/billing-app"), ()])
def test_a_member_of_a_production_environment_refuses_whatever_the_name_says(
    run_cli, write_config, write_profile, write_environment, tmp_path, context
):
    ran = tmp_path / "ran.txt"
    write_environment("acme-live", {"production": True, "connections": ["qa-db"]})
    write_config("acme/billing-app/product.json", {"environments": ["acme-live"]})
    write_profile("qa-db", "TOKEN=s3cret-value\n", production=False)

    result = run_cli("connection", "run", *context, "qa-db", "--", *touch_command(ran))

    assert result.code == 4
    assert "decided by its environment" in result.json["reason"]
    assert not ran.exists()


def test_a_member_of_a_non_production_environment_runs_whatever_the_name_says(
    run_cli, write_profile, write_environment, tmp_path
):
    ran = tmp_path / "ran.txt"
    write_environment(
        "acme-sandbox", {"production": False, "connections": ["acme-prod-api"]}
    )
    write_profile("acme-prod-api", "TOKEN=s3cret-value\n")

    result = run_cli("connection", "run", "acme-prod-api", "--", *touch_command(ran))

    assert result.code == 0, result.err
    assert result.json["production_source"] == "environment"
    assert ran.exists()


def test_a_sensitive_profile_is_refused_until_it_is_approved(
    run_cli, write_config, write_profile, tmp_path
):
    ran = tmp_path / "ran.txt"
    write_config("acme/billing-app/product.json", {"sensitive": ["edx-int"]})
    write_profile("edx-int", "TOKEN=s3cret-value\n")
    context = ("--context", "acme/billing-app")

    refused = run_cli(
        "connection", "run", *context, "edx-int", "--", *touch_command(ran)
    )

    assert refused.code == 4
    assert "sensitive" in refused.json["reason"]
    assert not ran.exists()

    approved = run_cli(
        "connection",
        "run",
        *context,
        "--approved",
        "edx-int",
        "--",
        *touch_command(ran),
    )

    assert approved.code == 0, approved.err
    assert ran.exists()


def test_a_sensitive_pattern_in_the_command_line_is_refused(
    run_cli, write_config, write_profile, tmp_path
):
    ran = tmp_path / "ran.txt"
    write_config("sdlc.json", {"sensitive": ["ledger-db.example.com"]})
    write_profile("qa", "TOKEN=s3cret-value\n")

    result = run_cli(
        "connection",
        "run",
        "qa",
        "--",
        *touch_command(ran),
        "https://ledger-db.example.com/accounts",
    )

    assert result.code == 4
    assert "ledger-db.example.com" in result.json["reason"]
    assert not ran.exists()


def test_a_dry_run_runs_nothing_and_reports_names_never_values(
    run_cli, write_profile, tmp_path
):
    ran = tmp_path / "ran.txt"
    write_profile("qa", "TOKEN=s3cret-value\nAPI_KEY=key-value-1\n")

    result = run_cli(
        "connection",
        "run",
        "--dry-run",
        "qa",
        "--",
        *touch_command(ran),
        "Bearer s3cret-value",
    )

    assert result.code == 0, result.err
    assert not ran.exists()
    report = result.json
    assert report["dry_run"] is True
    assert report["variables"] == ["TOKEN", "API_KEY"]
    assert report["would_refuse"] is False
    assert report["command"][-1] == "Bearer ***"
    assert "s3cret-value" not in result.out + result.err
    assert "key-value-1" not in result.out + result.err


def test_a_dry_run_reports_a_refusal_instead_of_exiting_4(
    run_cli, write_profile, tmp_path
):
    ran = tmp_path / "ran.txt"
    write_profile("edx-prod", "TOKEN=s3cret-value\n")

    result = run_cli(
        "connection", "run", "--dry-run", "edx-prod", "--", *touch_command(ran)
    )

    assert result.code == 0, result.err
    assert result.json["would_refuse"] is True
    assert "production" in result.json["reason"]
    assert not ran.exists()


def test_a_connection_string_key_reaches_the_child_and_is_masked(
    run_cli, write_profile
):
    write_profile(
        "qa",
        "CONNECTION_STRING=postgres://app:s3cret-pw@db.example.com/orders\n",
        kind="database",
    )

    result = run_child(
        run_cli, "qa", "import os; print(os.environ['CONNECTION_STRING'])"
    )

    assert result.code == 0, result.err
    assert result.json["stdout"].strip() == "***"
    assert "s3cret-pw" not in result.out + result.err


def test_a_dry_run_names_the_public_variables_beside_the_secret_ones(
    run_cli, write_profile, tmp_path
):
    ran = tmp_path / "ran.txt"
    write_profile(
        "qa", "TOKEN=s3cret-value\n", public={"BASE_URL": "https://api.example.com"}
    )

    result = run_cli("connection", "run", "--dry-run", "qa", "--", *touch_command(ran))

    assert result.code == 0, result.err
    assert result.json["variables"] == ["BASE_URL", "TOKEN"]


def test_a_directory_without_a_descriptor_is_refused(run_cli, write_profile, tmp_path):
    ran = tmp_path / "ran.txt"
    write_profile("qa", "TOKEN=s3cret-value\n", descriptor=False)

    result = run_cli("connection", "run", "qa", "--", *touch_command(ran))

    assert result.code == 1
    assert "connection check" in result.err
    assert not ran.exists()


def test_a_loose_secrets_file_in_the_home_is_not_a_connection(
    run_cli, sdlc_home, tmp_path
):
    ran = tmp_path / "ran.txt"
    home = sdlc_home / ".connections"
    home.mkdir(parents=True)
    (home / "qa.md").write_text('+++\nkind = "rest"\n+++\n', encoding="utf-8")
    (home / "qa.env").write_text("TOKEN=s3cret-value\n", encoding="utf-8")

    result = run_cli("connection", "run", "qa", "--", *touch_command(ran))

    assert result.code == 1
    assert "no connection 'qa'" in result.err
    assert not ran.exists()


def test_a_public_key_that_looks_like_a_secret_is_refused_because_it_would_not_be_masked(
    run_cli, write_profile, tmp_path
):
    ran = tmp_path / "ran.txt"
    write_profile("qa", public={"API_KEY": "key-value-1"})

    result = run_cli("connection", "run", "qa", "--", *touch_command(ran))

    assert result.code == 1
    assert "connection check" in result.err
    assert not ran.exists()


@pytest.mark.parametrize(
    "named", [None, {"surface": "gone"}], ids=["no surface", "unknown surface"]
)
@pytest.mark.parametrize("dry_run", [False, True], ids=["run", "dry run"])
def test_a_connection_without_its_surface_is_refused_naming_connect(
    run_cli, write_profile, tmp_path, named, dry_run
):
    ran = tmp_path / "ran.txt"
    write_profile("qa", "TOKEN=abc123456\n", kind=None, extra=named)
    options = ["--dry-run"] if dry_run else []

    result = run_cli(
        "connection",
        "run",
        *options,
        "qa",
        "--",
        PYTHON,
        "-c",
        "open(__import__('sys').argv[1], 'w')",
        str(ran),
    )

    assert result.code == 1
    assert "has no surface" in result.err
    assert "/sdlc:connect" in result.err
    assert not ran.exists()
