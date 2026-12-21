"""One seam: a script's command line, run from a script folder built from the templates."""

import json
from pathlib import Path

import pytest

from conftest import ScriptTool, lines


def test_writer_without_apply_plans_and_writes_nothing(
    script_tool: ScriptTool, tmp_path: Path
):
    target = tmp_path / "target.json"
    script_tool.profile(
        "local-dev",
        dotenv={"EXAMPLE_TARGET_FILE": str(target)},
        profile_json={"items": {"a": 1}},
    )

    result = script_tool.run("command.py", "--profile", "local-dev")

    assert lines(result.out)[0] == "Profile: local-dev (non-production); mode: plan"
    assert lines(result.out)[-1].startswith("Result: OK (exit 0): ")
    assert result.code == 0
    assert not target.exists()


def greeting(result) -> str:
    return next(
        line.split("=", 1)[1]
        for line in lines(result.out)
        if line.startswith("greeting=")
    )


def test_default_is_used_when_nothing_sets_a_value(script_tool: ScriptTool):
    script_tool.profile("acme-dev")

    assert (
        greeting(script_tool.run("echo_settings.py", "--profile", "acme-dev"))
        == "from-default"
    )


def test_environment_profile_json_beats_the_default(script_tool: ScriptTool):
    script_tool.profile("acme-dev", profile_json={"greeting": "from-env-json"})

    assert (
        greeting(script_tool.run("echo_settings.py", "--profile", "acme-dev"))
        == "from-env-json"
    )


def test_scope_profile_json_beats_the_environment_one(script_tool: ScriptTool):
    script_tool.profile("acme-dev", profile_json={"greeting": "from-env-json"})
    script_tool.profile("acme-dev/tenant", profile_json={"greeting": "from-scope-json"})

    assert (
        greeting(script_tool.run("echo_settings.py", "--profile", "acme-dev/tenant"))
        == "from-scope-json"
    )


def test_environment_dotenv_beats_profile_json(script_tool: ScriptTool):
    script_tool.profile("acme-dev", dotenv={"FIXTURE_GREETING": "from-env-dotenv"})
    script_tool.profile("acme-dev/tenant", profile_json={"greeting": "from-scope-json"})

    assert (
        greeting(script_tool.run("echo_settings.py", "--profile", "acme-dev/tenant"))
        == "from-env-dotenv"
    )


def test_scope_dotenv_beats_the_environment_one(script_tool: ScriptTool):
    script_tool.profile("acme-dev", dotenv={"FIXTURE_GREETING": "from-env-dotenv"})
    script_tool.profile(
        "acme-dev/tenant", dotenv={"FIXTURE_GREETING": "from-scope-dotenv"}
    )

    assert (
        greeting(script_tool.run("echo_settings.py", "--profile", "acme-dev/tenant"))
        == "from-scope-dotenv"
    )


def test_process_environment_beats_profile_files(script_tool: ScriptTool):
    script_tool.profile(
        "acme-dev/tenant", dotenv={"FIXTURE_GREETING": "from-scope-dotenv"}
    )

    result = script_tool.run(
        "echo_settings.py",
        "--profile",
        "acme-dev/tenant",
        env={"FIXTURE_GREETING": "from-shell"},
    )

    assert greeting(result) == "from-shell"


def test_flag_beats_process_environment(script_tool: ScriptTool):
    script_tool.profile("acme-dev")

    result = script_tool.run(
        "echo_settings.py",
        "--profile",
        "acme-dev",
        "--greeting",
        "from-flag",
        env={"FIXTURE_GREETING": "from-shell"},
    )

    assert greeting(result) == "from-flag"


def test_a_secret_has_no_flag(script_tool: ScriptTool):
    script_tool.profile("acme-dev")

    result = script_tool.run(
        "echo_settings.py", "--profile", "acme-dev", "--token", "abc"
    )

    assert result.code == 2


def test_a_missing_required_setting_stops_with_usage(script_tool: ScriptTool):
    script_tool.profile("acme-dev")

    result = script_tool.run("requires_region.py", "--profile", "acme-dev")

    assert result.code == 2
    assert "main ran" not in result.out
    assert (
        lines(result.out)[-1]
        == "Result: USAGE (exit 2): missing setting FIXTURE_REGION"
    )


def test_an_unknown_profile_key_stops_with_usage(script_tool: ScriptTool):
    script_tool.profile(
        "acme-dev", dotenv={"FIXTURE_REGION": "west"}, profile_json={"regoin": "east"}
    )

    result = script_tool.run("requires_region.py", "--profile", "acme-dev")

    assert result.code == 2
    assert "main ran" not in result.out
    assert (
        lines(result.out)[-1]
        == "Result: USAGE (exit 2): unknown key in profile.json: regoin"
    )


def test_a_leftover_placeholder_stops_with_usage(script_tool: ScriptTool):
    script_tool.profile(
        "acme-dev",
        dotenv={"FIXTURE_REGION": "west", "FIXTURE_CLIENT_ID": "<CLIENT_ID>"},
        profile_json={"tenants": [{"id": "<TENANT_ID>"}]},
    )

    result = script_tool.run("requires_region.py", "--profile", "acme-dev")

    assert result.code == 2
    assert "main ran" not in result.out
    assert (
        lines(result.out)[-1]
        == "Result: USAGE (exit 2): placeholders left: client_id, tenants[0].id"
    )


def test_profile_is_required(script_tool: ScriptTool):
    result = script_tool.run("requires_region.py")

    assert result.code == 2


def test_a_profile_name_cannot_leave_the_profiles_folder(script_tool: ScriptTool):
    result = script_tool.run(
        "requires_region.py", "--profile", "../acme-dev", env={"FIXTURE_REGION": "west"}
    )

    assert result.code == 2
    assert "main ran" not in result.out


def provision_profile(
    script_tool: ScriptTool, spec: str, target: Path, **dotenv: str
) -> None:
    script_tool.profile(
        spec,
        dotenv={"EXAMPLE_TARGET_FILE": str(target), **dotenv},
        profile_json={"items": {"a": 1}},
    )


def test_apply_writes_and_says_so(script_tool: ScriptTool, tmp_path: Path):
    target = tmp_path / "target.json"
    provision_profile(script_tool, "acme-dev", target)

    result = script_tool.run("command.py", "--profile", "acme-dev", "--apply")

    assert lines(result.out)[0] == "Profile: acme-dev (non-production); mode: apply"
    assert result.code == 0
    assert json.loads(target.read_text(encoding="utf-8")) == {"a": 1}


def banner(
    script_tool: ScriptTool,
    spec: str,
    tmp_path: Path,
    env: dict[str, str] | None = None,
    **dotenv: str,
) -> str:
    provision_profile(script_tool, spec, tmp_path / "target.json", **dotenv)
    return lines(script_tool.run("command.py", "--profile", spec, env=env).out)[0]


@pytest.mark.parametrize(
    ("environment", "mark"),
    [
        ("acme-prod", "production"),
        ("acme", "production"),
        ("acme-dev-prod-mirror", "production"),
        ("acme-pre-prod", "non-production"),
        ("acme-dev", "non-production"),
    ],
)
def test_the_environment_name_decides_production(
    script_tool: ScriptTool, tmp_path: Path, environment: str, mark: str
):
    shown = banner(script_tool, environment, tmp_path)

    assert shown == f"Profile: {environment} ({mark}); mode: plan"


def test_production_true_forces_production_on(script_tool: ScriptTool, tmp_path: Path):
    assert (
        banner(script_tool, "acme-dev", tmp_path, PRODUCTION="true")
        == "Profile: acme-dev (production); mode: plan"
    )


def test_production_true_in_the_shell_forces_production_on(
    script_tool: ScriptTool, tmp_path: Path
):
    shown = banner(script_tool, "acme-dev", tmp_path, env={"PRODUCTION": "true"})

    assert shown == "Profile: acme-dev (production); mode: plan"


def test_production_false_never_turns_production_off(
    script_tool: ScriptTool, tmp_path: Path
):
    assert (
        banner(script_tool, "acme-prod", tmp_path, PRODUCTION="false")
        == "Profile: acme-prod (production); mode: plan"
    )


def test_apply_on_production_without_confirmation_is_refused(
    script_tool: ScriptTool, tmp_path: Path
):
    target = tmp_path / "target.json"
    provision_profile(script_tool, "acme-prod", target)

    result = script_tool.run("command.py", "--profile", "acme-prod", "--apply")

    assert result.code == 4
    assert lines(result.out)[-1].startswith("Result: REFUSED (exit 4): ")
    assert not target.exists()


def test_apply_on_production_with_confirmation_writes(
    script_tool: ScriptTool, tmp_path: Path
):
    target = tmp_path / "target.json"
    provision_profile(script_tool, "acme-prod", target)

    result = script_tool.run(
        "command.py", "--profile", "acme-prod", "--apply", "--confirm-production"
    )

    assert result.code == 0
    assert target.exists()


SECRET = "s3cr3t-value"


def misbehave(script_tool: ScriptTool, mode: str, stdin: str = ""):
    script_tool.profile(
        "acme-dev", dotenv={"FIXTURE_TOKEN": SECRET, "FIXTURE_MODE": mode}
    )
    return script_tool.run("misbehave.py", "--profile", "acme-dev", stdin=stdin)


def test_a_secret_never_reaches_the_output(script_tool: ScriptTool):
    result = misbehave(script_tool, "echo")

    assert SECRET not in result.out + result.err
    assert "token is ***" in result.out
    assert "bad token ***" in result.err


def test_an_exception_fails_with_its_message_masked(script_tool: ScriptTool):
    result = misbehave(script_tool, "raise")

    assert result.code == 1
    assert (
        lines(result.out)[-1]
        == "Result: FAILED (exit 1): RuntimeError: server rejected token ***"
    )
    assert SECRET not in result.out + result.err


def test_a_lost_connection_is_unreachable(script_tool: ScriptTool):
    result = misbehave(script_tool, "unreachable")

    assert result.code == 3
    assert (
        lines(result.out)[-1]
        == "Result: UNREACHABLE (exit 3): ConnectionError: connection refused"
    )


def test_declining_a_confirmation_aborts(script_tool: ScriptTool):
    result = misbehave(script_tool, "confirm", stdin="n\n")

    assert result.code == 130
    assert lines(result.out)[-1].startswith("Result: ABORTED (exit 130): ")


def test_accepting_a_confirmation_goes_on(script_tool: ScriptTool):
    result = misbehave(script_tool, "confirm", stdin="y\n")

    assert result.code == 0
    assert lines(result.out)[-1] == "Result: OK (exit 0): confirmed"


def test_wizard_help_exits_ok(script_tool: ScriptTool):
    result = script_tool.run("wizard.py", "--help")

    assert result.code == 0


def test_wizard_page_never_reaches_the_real_browser(script_tool: ScriptTool):
    script_tool.profile("acme-dev")

    script_tool.run("wizard.py", "--profile", "acme-dev", timeout=20)

    assert script_tool.opened_urls == ["https://example.com/dashboard/api-keys"]


def test_wizard_with_no_input_aborts_instead_of_waiting(script_tool: ScriptTool):
    script_tool.profile("acme-dev")

    result = script_tool.run("wizard.py", "--profile", "acme-dev", timeout=20)

    assert result.code == 130
    assert lines(result.out)[0] == "Profile: acme-dev (non-production); mode: guided"
    assert (
        lines(result.out)[-1]
        == "Result: ABORTED (exit 130): no input for EXAMPLE_PUBLISHABLE_KEY"
    )


def test_wizard_writes_the_profile_and_keeps_saved_values_on_a_rerun(
    script_tool: ScriptTool,
):
    profile = script_tool.profile("acme-dev")
    secret = "s3cr3t-from-wizard"

    first = script_tool.run(
        "wizard.py", "--profile", "acme-dev", stdin=f"\npk-123\n{secret}\n", timeout=20
    )
    again = script_tool.run(
        "wizard.py", "--profile", "acme-dev", stdin="\n\n\n", timeout=20
    )

    env = (profile / ".env").read_text(encoding="utf-8")
    assert first.code == 0
    assert lines(first.out)[-1] == "Result: OK (exit 0): 1 of 1 stages done"
    assert secret not in first.out + first.err
    assert again.code == 0
    assert env.splitlines() == [
        "EXAMPLE_PUBLISHABLE_KEY='pk-123'",
        f"EXAMPLE_SECRET_KEY='{secret}'",
    ]


def test_an_http_error_status_fails_instead_of_being_unreachable(
    script_tool: ScriptTool,
):
    result = misbehave(script_tool, "http")

    assert result.code == 1
    assert lines(result.out)[-1].startswith("Result: FAILED (exit 1): HTTPError")


def test_production_false_in_the_shell_never_overrides_the_profile(
    script_tool: ScriptTool, tmp_path: Path
):
    shown = banner(
        script_tool,
        "acme-dev",
        tmp_path,
        env={"PRODUCTION": "false"},
        PRODUCTION="true",
    )

    assert shown == "Profile: acme-dev (production); mode: plan"


def test_a_usage_error_from_the_flags_still_ends_in_a_result_line(
    script_tool: ScriptTool,
):
    result = script_tool.run("requires_region.py", "--no-such-flag")

    assert result.code == 2
    assert lines(result.out)[-1].startswith("Result: USAGE (exit 2): ")


def test_a_structured_setting_has_no_flag(script_tool: ScriptTool):
    script_tool.profile("acme-dev", dotenv={"FIXTURE_REGION": "west"})

    result = script_tool.run(
        "requires_region.py", "--profile", "acme-dev", "--tenants", "x"
    )

    assert result.code == 2
    assert "main ran" not in result.out
