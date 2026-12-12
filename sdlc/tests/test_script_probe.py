"""One seam: a probe's command line, run from a script folder built from the templates."""

import json
from pathlib import Path

from conftest import Result, ScriptTool, lines


def probe(
    script_tool: ScriptTool,
    scenario: str,
    *argv: str,
    profile_json: dict | None = None,
    **env: str,
) -> Result:
    script_tool.profile(
        "acme-dev",
        dotenv={"FIXTURE_SCENARIO": scenario, **env},
        profile_json=profile_json,
    )
    return script_tool.run("fixture_probe.py", "--profile", "acme-dev", *argv)


def status_of(result: Result, check: str) -> str:
    row = next(
        line.split() for line in lines(result.out) if line.split()[2:3] == [check]
    )
    return row[0]


def test_a_failing_check_fails_the_probe_and_its_group(script_tool: ScriptTool):
    result = probe(script_tool, "mixed")

    assert result.code == 1
    assert lines(result.out)[-1] == "Result: FAILED (exit 1): 1 of 4 checks failed"
    assert status_of(result, "rows") == "FAIL"
    assert status_of(result, "index") == "WARN"
    assert "  auth: PASS" in lines(result.out)
    assert "  data: FAIL" in lines(result.out)


def test_a_warning_does_not_fail_the_probe(script_tool: ScriptTool):
    result = probe(script_tool, "warn")

    assert result.code == 0
    assert (
        lines(result.out)[-1]
        == "Result: OK (exit 0): 2 of 2 checks passed, 1 with a warning"
    )


def test_a_check_whose_need_failed_is_skipped(script_tool: ScriptTool):
    result = probe(script_tool, "needs")

    assert status_of(result, "token") == "FAIL"
    assert status_of(result, "workspace") == "SKIPPED"
    assert lines(result.out)[-1] == "Result: FAILED (exit 1): 1 of 2 checks failed"


def test_a_failing_info_check_does_not_change_the_result(script_tool: ScriptTool):
    result = probe(script_tool, "info")

    assert status_of(result, "note") == "FAIL"
    assert result.code == 0


def test_a_probe_that_ran_no_check_fails(script_tool: ScriptTool):
    result = probe(script_tool, "none")

    assert result.code == 1
    assert lines(result.out)[-1] == "Result: FAILED (exit 1): no checks ran"


def test_a_failing_precondition_stops_the_probe_as_unreachable(
    script_tool: ScriptTool, tmp_path: Path
):
    result = probe(script_tool, "precondition", FIXTURE_COUNTER=str(tmp_path / "calls"))

    assert result.code == 3
    assert "later ran" not in result.out
    assert status_of(result, "reachable") == "ERROR"
    assert lines(result.out)[-1].startswith("Result: UNREACHABLE (exit 3): ")


def test_an_error_with_no_failure_is_unreachable_after_retries(
    script_tool: ScriptTool, tmp_path: Path
):
    counter = tmp_path / "calls"

    result = probe(script_tool, "error", FIXTURE_COUNTER=str(counter))

    assert result.code == 3
    assert (
        lines(result.out)[-1]
        == "Result: UNREACHABLE (exit 3): 1 of 1 checks could not run"
    )
    assert counter.read_text(encoding="utf-8") == "3"


def test_a_failure_is_never_retried(script_tool: ScriptTool, tmp_path: Path):
    counter = tmp_path / "calls"

    result = probe(script_tool, "fail-once", FIXTURE_COUNTER=str(counter))

    assert result.code == 1
    assert counter.read_text(encoding="utf-8") == "1"


def test_fan_out_compares_each_item_with_its_expected_value_from_the_profile(
    script_tool: ScriptTool,
):
    result = probe(script_tool, "fanout", profile_json={"expected": {"a": 1, "b": 2}})

    assert status_of(result, "value:a") == "PASS"
    assert status_of(result, "value:b") == "FAIL"
    assert result.code == 1


def test_item_runs_only_that_item(script_tool: ScriptTool):
    result = probe(
        script_tool,
        "fanout",
        "--item",
        "a",
        profile_json={"expected": {"a": 1, "b": 2}},
    )

    assert result.code == 0
    assert lines(result.out)[-1] == "Result: OK (exit 0): 2 of 2 checks passed"


def test_only_runs_only_that_group(script_tool: ScriptTool):
    result = probe(script_tool, "mixed", "--only", "auth")

    assert result.code == 0
    assert lines(result.out)[-1] == "Result: OK (exit 0): 1 of 1 checks passed"


def test_wait_polls_until_the_probe_passes(script_tool: ScriptTool, tmp_path: Path):
    result = probe(
        script_tool,
        "eventually",
        "--wait",
        "10",
        "--wait-interval",
        "0.05",
        FIXTURE_COUNTER=str(tmp_path / "calls"),
    )

    assert result.code == 0
    assert lines(result.out)[-1] == "Result: OK (exit 0): 1 of 1 checks passed"


def test_wait_reports_the_timeout(script_tool: ScriptTool, tmp_path: Path):
    result = probe(
        script_tool,
        "eventually",
        "--wait",
        "0.3",
        "--wait-interval",
        "0.05",
        FIXTURE_COUNTER=str(tmp_path / "calls"),
        FIXTURE_PASSES_ON="1000",
    )

    assert result.code == 1
    assert (
        lines(result.out)[-1]
        == "Result: FAILED (exit 1): 1 of 1 checks failed; still failing after waiting 0.3s"
    )


def test_json_writes_every_check_as_evidence(script_tool: ScriptTool, tmp_path: Path):
    evidence = tmp_path / "evidence.json"

    result = probe(script_tool, "mixed", "--json", str(evidence))

    document = json.loads(evidence.read_text(encoding="utf-8"))
    assert result.code == 1
    assert document["result"] == "FAILED"
    assert document["groups"] == {"auth": "PASS", "data": "FAIL"}
    rows = {check["id"]: check for check in document["checks"]}
    assert set(rows) == {"token", "rows", "schema", "index"}
    assert rows["rows"]["status"] == "FAIL"
    assert rows["rows"]["observed"] == 3
    assert rows["rows"]["expected"] == 5
    assert set(rows["rows"]) >= {
        "id",
        "group",
        "status",
        "observed",
        "expected",
        "duration_ms",
    }


def test_the_probe_template_proves_what_the_command_template_applied(
    script_tool: ScriptTool, tmp_path: Path
):
    target = tmp_path / "target.json"
    script_tool.profile(
        "acme-dev",
        dotenv={"EXAMPLE_TARGET_FILE": str(target)},
        profile_json={"items": {"a": 1}},
    )

    before = script_tool.run("probe.py", "--profile", "acme-dev")
    script_tool.run("command.py", "--profile", "acme-dev", "--apply")
    after = script_tool.run("probe.py", "--profile", "acme-dev")

    assert before.code == 1
    assert after.code == 0
    assert lines(after.out)[-1] == "Result: OK (exit 0): 3 of 3 checks passed"


def test_wait_until_polls_one_check_until_its_condition_holds(
    script_tool: ScriptTool, tmp_path: Path
):
    counter = tmp_path / "calls"

    result = probe(script_tool, "wait-until", FIXTURE_COUNTER=str(counter))

    assert result.code == 0
    assert counter.read_text(encoding="utf-8") == "3"


def test_wait_until_fails_its_check_at_the_deadline(script_tool: ScriptTool):
    result = probe(script_tool, "wait-until-timeout")

    assert status_of(result, "settled") == "FAIL"
    assert result.code == 1


def test_an_http_error_in_a_check_fails_it_without_retrying(
    script_tool: ScriptTool, tmp_path: Path
):
    counter = tmp_path / "calls"

    result = probe(script_tool, "http-404", FIXTURE_COUNTER=str(counter))

    assert status_of(result, "live") == "FAIL"
    assert result.code == 1
    assert counter.read_text(encoding="utf-8") == "1"


def test_a_skipped_gating_check_keeps_the_probe_from_passing(script_tool: ScriptTool):
    result = probe(script_tool, "needs-info")

    assert status_of(result, "token") == "SKIPPED"
    assert result.code == 3
    assert (
        lines(result.out)[-1] == "Result: UNREACHABLE (exit 3): 1 of 2 checks skipped"
    )


def test_only_a_check_whose_need_was_left_out_is_inconclusive(script_tool: ScriptTool):
    result = probe(script_tool, "needs", "--only", "workspace")

    assert result.code == 3


def test_a_group_of_info_checks_gets_its_own_verdict(script_tool: ScriptTool):
    result = probe(script_tool, "only-info")

    assert "  notes: PASS" in lines(result.out)
    assert result.code == 0


def test_json_without_a_path_writes_the_evidence_to_stdout(script_tool: ScriptTool):
    result = probe(script_tool, "warn", "--json")

    document = json.loads(result.out)
    assert document["result"] == "OK"
    assert (
        lines(result.err)[-1]
        == "Result: OK (exit 0): 2 of 2 checks passed, 1 with a warning"
    )


def test_a_callable_expected_is_shown_by_its_name(
    script_tool: ScriptTool, tmp_path: Path
):
    evidence = tmp_path / "evidence.json"

    result = probe(script_tool, "predicates", "--json", str(evidence))

    expected = {
        check["id"]: check["expected"]
        for check in json.loads(evidence.read_text(encoding="utf-8"))["checks"]
    }
    assert expected == {"named": "is_object", "anonymous": "a predicate"}
    assert "<function" not in result.out
