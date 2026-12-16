import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import publish_remote_plans as script

PLAN = """# Implementation Plan - [github:7: Cache it](https://example.test/7)

## Progress

| Phase | Activity | Status |
| ----- | -------- | ------ |

## Workspace

### Scan roots

- `C:/src` - default scan root

### Worktrees

| Repository | Branch     | Kind   | Path            |
| ---------- | ---------- | ------ | --------------- |
| billing    | feat/7-ok  | linked | `C:/src/b-wt`   |

### Plain directories

| Plain directory | Path       |
| --------------- | ---------- |
| notes           | `C:/notes` |

### Projects

| Project | Lives in | Path | Technology |
| ------- | -------- | ---- | ---------- |
| api     | billing  | src  | Python     |

## Decisions

- **x** - y.

## Phase 1: Build

### Step 1.1

**Status:** Pending
"""

PULLS = """# Pull requests

Status as of 2026-11-20 10:00 UTC.

- [acme/billing#12](https://github.com/acme/billing/pull/12) - open
- [acme/billing#12](https://github.com/acme/billing/pull/12) - open
"""


def put(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def ticket(home: Path, source="github", id="7", *, plan=PLAN, comments=()) -> Path:
    directory = home / "acme" / "billing" / source / id
    put(directory / "ticket.json", json.dumps({"source": source, "id": id}))
    if plan is not None:
        put(directory / "plan.md", plan)
    put(directory / "raw" / "raw.json", json.dumps({"comments": list(comments)}))
    return directory


class FakeCli:
    def __init__(self, statuses: dict[str, list[str]]):
        self.statuses = statuses
        self.calls: list[list[str]] = []
        self.bodies: list[str] = []

    def __call__(self, args: list[str]) -> dict:
        self.calls.append(args)
        if args[:1] == ["fetch"]:
            return {"status": self.statuses[args[1]].pop(0)}
        if args[:2] == ["plan", "publish"]:
            self.bodies.append(
                Path(args[args.index("--body-file") + 1]).read_text(encoding="utf-8")
            )
            return {"comment": {"action": "created"}}
        return {}


def test_a_remote_ticket_with_a_local_plan_and_no_plan_comment_is_missing(tmp_path):
    ticket(tmp_path)
    cli = FakeCli({"github:7": ["journal_only"]})

    drifts, failures = script.reconcile(tmp_path, cli, apply=False)

    assert [(d.ticket.ref, d.kind) for d in drifts] == [("github:7", "missing")]
    assert failures == []
    assert all(call[0] == "fetch" for call in cli.calls)


@pytest.mark.parametrize(
    "key", ["body", "text"], ids=["github comment", "azure devops comment"]
)
def test_a_plan_comment_in_a_current_mirror_is_no_drift(tmp_path, key):
    ticket(tmp_path, comments=[{key: "sdlc-plan\n\n# Plan"}])

    drifts, _ = script.reconcile(
        tmp_path, FakeCli({"github:7": ["unchanged"]}), apply=False
    )

    assert drifts == []


def test_local_tickets_and_remote_tickets_without_a_plan_are_left_alone(tmp_path):
    ticket(tmp_path, source="local", id="retry")
    ticket(tmp_path, id="8", plan=None)
    cli = FakeCli({})

    assert script.reconcile(tmp_path, cli, apply=True) == ([], [])
    assert cli.calls == []


def test_the_fix_publishes_the_plan_with_its_pull_requests_and_no_paths(tmp_path):
    directory = ticket(tmp_path)
    put(directory / "pulls.md", PULLS)
    cli = FakeCli({"github:7": ["unchanged"]})

    drifts, failures = script.reconcile(tmp_path, cli, apply=True)

    assert failures == [] and len(drifts) == 1
    assert cli.calls[-1][:3] == ["plan", "publish", "github:7"]
    assert cli.calls[-1][-2:] == ["--context", "acme/billing"]
    body = cli.bodies[0]
    assert (
        "## Pull requests\n\n- https://github.com/acme/billing/pull/12\n\n## Decisions"
        in body
    )
    assert body.count("pull/12") == 1
    assert (
        "C:/" not in body
        and "### Scan roots" not in body
        and "### Plain directories" not in body
    )
    assert "| billing | feat/7-ok | linked |" in body
    assert "| api     | billing  | src  | Python     |" in body
    assert not (directory / "pulls.md").exists()


def test_a_plan_without_pull_requests_gets_a_section_saying_none_yet(tmp_path):
    assert "## Pull requests\n\nNone yet.\n\n## Decisions" in script.with_pull_requests(
        PLAN, []
    )


def test_urls_join_an_existing_section_once(tmp_path):
    plan = "# P\n\n## Pull requests\n\nNone yet.\n\n## Phase 1: x\n"

    once = script.with_pull_requests(plan, ["https://h/pull/1"])

    assert once == "# P\n\n## Pull requests\n\n- https://h/pull/1\n\n## Phase 1: x\n"
    assert script.with_pull_requests(once, ["https://h/pull/1"]) == once


def test_a_stale_mirror_is_synced_then_published_when_still_missing(tmp_path):
    ticket(tmp_path)
    cli = FakeCli({"github:7": ["changed", "journal_only"]})

    drifts, failures = script.reconcile(tmp_path, cli, apply=True)

    assert [d.kind for d in drifts] == ["different"] and failures == []
    assert [call[0] for call in cli.calls] == ["fetch", "sync", "fetch", "plan"]


def test_a_stale_mirror_that_sync_shows_already_published_is_not_published_again(
    tmp_path,
):
    directory = ticket(tmp_path)
    cli = FakeCli({"github:7": ["plan_changed", "unchanged"]})

    def sync_brings_the_comment(args):
        if args[0] == "sync":
            put(
                directory / "raw" / "raw.json",
                json.dumps({"comments": [{"body": "sdlc-plan\n\nx"}]}),
            )
        return cli(args)

    _, failures = script.reconcile(tmp_path, sync_brings_the_comment, apply=True)

    assert failures == []
    assert [call[0] for call in cli.calls] == ["fetch", "sync", "fetch"]


def test_a_failed_publish_is_reported_and_the_rest_still_run(tmp_path):
    first = ticket(tmp_path, id="7")
    put(first / "pulls.md", PULLS)
    ticket(tmp_path, id="9")
    cli = FakeCli({"github:7": ["unchanged"], "github:9": ["unchanged"]})

    def refuses_seven(args):
        if args[:3] == ["plan", "publish", "github:7"]:
            raise RuntimeError("changed upstream since it was mirrored")
        return cli(args)

    drifts, failures = script.reconcile(tmp_path, refuses_seven, apply=True)

    assert len(drifts) == 2
    assert failures == [
        "acme/billing github:7: not fixed: changed upstream since it was mirrored"
    ]
    assert (first / "pulls.md").exists()
    assert cli.calls[-1][:3] == ["plan", "publish", "github:9"]


def test_the_fix_reports_the_action_the_verb_took(tmp_path):
    ticket(tmp_path)
    found = next(script.remote_tickets(tmp_path))

    assert script.fix(FakeCli({}), script.Drift(found, "missing", "", "")) == "created"
