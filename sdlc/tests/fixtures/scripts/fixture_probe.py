"""Kind: probe.

A test fixture: runs the checks of the scenario FIXTURE_SCENARIO names."""

import urllib.error
from email.message import Message
from pathlib import Path

from _scriptlib import CheckFailed, Context, Option, Script, wait_until

SCRIPT = Script(
    kind="probe",
    description=__doc__,
    writes=False,
    options=[
        Option("scenario", "Scenario:", env="FIXTURE_SCENARIO"),
        Option("counter", "Call counter file:", env="FIXTURE_COUNTER", required=False),
        Option(
            "passes_on",
            "Call on which `eventually` passes:",
            env="FIXTURE_PASSES_ON",
            default="3",
        ),
        Option("expected", "Expected values per item (profile.json only):", default={}),
    ],
)


def count(context: Context) -> int:
    path = Path(context.settings["counter"])
    calls = int(path.read_text(encoding="utf-8")) + 1 if path.exists() else 1
    path.write_text(str(calls), encoding="utf-8")
    return calls


def lost(context: Context):
    count(context)
    raise ConnectionError("connection refused")


def wrong(context: Context):
    count(context)
    raise CheckFailed("the row count is wrong")


def is_object(value: object) -> bool:
    return isinstance(value, dict)


def not_found(context: Context):
    count(context)
    raise urllib.error.HTTPError(
        "https://example.test", 404, "Not Found", Message(), None
    )


def main(context: Context):
    probe = context.probe
    scenario = context.settings["scenario"]
    if scenario == "mixed":
        probe.check("token", lambda: "abc", group="auth")
        probe.check("rows", lambda: 3, group="data", expected=5)
        probe.check("schema", lambda: "v2", group="data", expected="v2")
        probe.check("index", lambda: False, group="data", severity="warn")
    elif scenario == "warn":
        probe.check("token", lambda: "abc", group="auth")
        probe.check("index", lambda: False, group="data", severity="warn")
    elif scenario == "needs":
        probe.check("token", lambda: None, group="auth")
        probe.check("workspace", lambda: "ws", group="fabric", needs=["token"])
    elif scenario == "info":
        probe.check("token", lambda: "abc", group="auth")
        probe.check("note", lambda: False, group="auth", gating=False)
    elif scenario == "precondition":
        probe.check(
            "reachable", lambda: lost(context), group="network", precondition=True
        )
        probe.check("later", lambda: print("later ran") or True, group="data")
    elif scenario == "error":
        probe.check("lost", lambda: lost(context), group="network")
    elif scenario == "fail-once":
        probe.check("wrong", lambda: wrong(context), group="data")
    elif scenario == "fanout":
        observed = {"a": 1, "b": 3}
        probe.check("token", lambda: "abc", group="auth")
        for item, value in context.settings["expected"].items():
            probe.check(
                f"value:{item}",
                lambda item=item: observed[item],
                group="values",
                item=item,
                expected=value,
            )
    elif scenario == "eventually":
        passes_on = int(context.settings["passes_on"])
        probe.check("ready", lambda: count(context) >= passes_on, group="deploy")
    elif scenario == "predicates":
        probe.check("named", lambda: {"a": 1}, group="shape", expected=is_object)
        probe.check(
            "anonymous", lambda: 3, group="shape", expected=lambda value: value > 2
        )
    elif scenario == "http-404":
        probe.check("live", lambda: not_found(context), group="deploy")
    elif scenario == "needs-info":
        probe.check("note", lambda: False, group="auth", gating=False)
        probe.check("token", lambda: "abc", group="auth", needs=["note"])
    elif scenario == "only-info":
        probe.check("token", lambda: "abc", group="auth")
        probe.check("note", lambda: True, group="notes", gating=False)
    elif scenario == "wait-until":
        passes_on = int(context.settings["passes_on"])
        probe.check(
            "settled",
            lambda: wait_until(
                lambda: count(context) >= passes_on, timeout=5, interval=0.05
            ),
            group="deploy",
        )
    elif scenario == "wait-until-timeout":
        probe.check(
            "settled",
            lambda: wait_until(lambda: False, timeout=0.2, interval=0.05),
            group="deploy",
        )
    return probe.finish()


if __name__ == "__main__":
    SCRIPT.run(main)
