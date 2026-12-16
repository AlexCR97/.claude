# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Kind: reconcile.

Publish each remote ticket's local plan as its `sdlc-plan` comment, once.

The drift is a GitHub or Azure DevOps ticket in the SDLC home that has a
local `plan.md` and no plan comment upstream. Its fix folds the ticket's
`pulls.md` into the plan's `## Pull requests` section, drops the
machine's paths from its Workspace, publishes it with `sdlc.py plan
publish`, and deletes `pulls.md`. A ticket whose mirror is behind
upstream is synced first, then decided again. Re-run on each machine
until no drift is left.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

from _scriptlib import Context, Exit, Option, Script, Unreachable

SCRIPT = Script(
    kind="reconcile",
    description=__doc__,
    writes=True,
    options=[
        Option(
            "sdlc_home",
            "The SDLC home to reconcile:",
            env="SDLC_HOME",
            default="~/.sdlc",
        ),
        Option(
            "sdlc_cli",
            "Path of the sdlc.py that publishes (one with `plan publish`):",
            env="SDLC_CLI",
            default="~/.claude/plugins/marketplaces/alexcr97/sdlc/shared/sdlc.py",
        ),
        Option(
            "json",
            "Also write the drift rows as JSON to this path:",
            env="DRIFT_JSON",
            required=False,
        ),
    ],
)

REMOTE_SOURCES = ("github", "ado")
# The statuses under which the mirror's comments match upstream's, so the
# mirror alone tells whether a plan comment exists.
CURRENT = ("unchanged", "journal_only", "journal_unmirrored")
MARKER = "sdlc-plan"
PULL_URL = re.compile(r"\((https?://[^)\s]+)\)")
NONE_YET = "None yet."

Cli = Callable[[list[str]], dict]


@dataclass(frozen=True)
class Ticket:
    directory: Path
    source: str
    id: str
    context: str

    @property
    def ref(self) -> str:
        return f"{self.source}:{self.id}"


@dataclass(frozen=True)
class Drift:
    ticket: Ticket
    kind: str
    source: str
    target: str


def remote_tickets(home: Path) -> Iterator[Ticket]:
    """Every GitHub or Azure DevOps ticket in the home that has a local plan."""
    for record in sorted(home.glob("*/*/*/*/ticket.json")):
        directory = record.parent
        source = directory.parent.name
        if source not in REMOTE_SOURCES or not (directory / "plan.md").is_file():
            continue
        namespace, product = directory.parents[2].name, directory.parents[1].name
        yield Ticket(directory, source, directory.name, f"{namespace}/{product}")


def is_plan(text: object) -> bool:
    if not isinstance(text, str):
        return False
    lines = [line.strip() for line in text.lstrip("﻿").splitlines()]
    return next((line for line in lines if line), "") == MARKER


def mirror_has_plan(ticket: Ticket) -> bool:
    raw = ticket.directory / "raw" / "raw.json"
    if not raw.is_file():
        return False
    comments = json.loads(raw.read_text(encoding="utf-8")).get("comments") or []
    return any(
        is_plan(value)
        for comment in comments
        if isinstance(comment, dict)
        for value in comment.values()
    )


def drift_of(ticket: Ticket, status: str) -> Drift | None:
    pulls = len(pull_urls(ticket.directory))
    local = f"local plan.md, {pulls} pull request(s) in pulls.md"
    if status in CURRENT:
        if mirror_has_plan(ticket):
            return None
        return Drift(ticket, "missing", local, "no sdlc-plan comment")
    return Drift(
        ticket,
        "different",
        local,
        f"mirror {status}: synced first, then published if still missing",
    )


def pull_urls(directory: Path) -> list[str]:
    pulls = directory / "pulls.md"
    if not pulls.is_file():
        return []
    urls = PULL_URL.findall(pulls.read_text(encoding="utf-8"))
    return list(dict.fromkeys(urls))


def section_span(lines: list[str], heading: str, level: str) -> tuple[int, int] | None:
    """The lines of the section `heading` opens, up to the next heading of its level or higher."""
    start = next((i for i, line in enumerate(lines) if line.strip() == heading), None)
    if start is None:
        return None
    higher = tuple("#" * n + " " for n in range(1, len(level) + 1))
    end = next(
        (i for i in range(start + 1, len(lines)) if lines[i].startswith(higher)),
        len(lines),
    )
    return start, end


def with_pull_requests(plan: str, urls: list[str]) -> str:
    """The plan with a `## Pull requests` section listing `urls` beside any it lists."""
    lines = plan.splitlines()
    span = section_span(lines, "## Pull requests", "##")
    if span is not None:
        start, end = span
        body = [line for line in lines[start + 1 : end] if line.strip()]
        listed = [line[2:].strip() for line in body if line.startswith("- ")]
        new = [url for url in urls if url not in listed]
        if not new:
            return plan
        kept = [line for line in body if line.strip() != NONE_YET]
        section = [lines[start], "", *kept, *(f"- {url}" for url in new), ""]
        return "\n".join([*lines[:start], *section, *lines[end:]]) + "\n"
    items = [f"- {url}" for url in urls] or [NONE_YET]
    section = ["## Pull requests", "", *items, ""]
    before = next(
        (
            i
            for i, line in enumerate(lines)
            if line.startswith(("## Decisions", "## Prerequisites", "## Phase "))
        ),
        None,
    )
    if before is None:
        return "\n".join([*lines, "", *section]).rstrip("\n") + "\n"
    return "\n".join([*lines[:before], *section, *lines[before:]]) + "\n"


def without_paths(plan: str) -> str:
    """The plan's Workspace with no machine's paths: no Scan roots or Plain directories, no Worktrees Path column."""
    lines = plan.splitlines()
    workspace = section_span(lines, "## Workspace", "##")
    if workspace is None:
        return plan
    start, end = workspace
    inner = lines[start:end]
    for heading in ("### Scan roots", "### Plain directories"):
        span = section_span(inner, heading, "###")
        if span is not None:
            inner = inner[: span[0]] + inner[span[1] :]
    worktrees = section_span(inner, "### Worktrees", "###")
    if worktrees is not None:
        first, last = worktrees
        table = [i for i in range(first, last) if inner[i].lstrip().startswith("|")]
        if table:
            cells = [c.strip() for c in inner[table[0]].strip().strip("|").split("|")]
            if "Path" in cells:
                column = cells.index("Path")
                for i in table:
                    row = [c.strip() for c in inner[i].strip().strip("|").split("|")]
                    del row[column]
                    inner[i] = "| " + " | ".join(row) + " |"
    return "\n".join([*lines[:start], *inner, *lines[end:]]) + "\n"


def migrated(ticket: Ticket) -> str:
    plan = (ticket.directory / "plan.md").read_text(encoding="utf-8")
    return without_paths(with_pull_requests(plan, pull_urls(ticket.directory)))


def subprocess_cli(cli_path: Path) -> Cli:
    def run(args: list[str]) -> dict:
        done = subprocess.run(
            [sys.executable, str(cli_path), *args],
            capture_output=True,
            check=False,
            text=True,
            encoding="utf-8",
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )
        if done.returncode != 0:
            message = (done.stderr or done.stdout).strip().splitlines()
            raise RuntimeError(message[-1] if message else f"exit {done.returncode}")
        return json.loads(done.stdout) if done.stdout.strip() else {}

    return run


def status_of(cli: Cli, ticket: Ticket) -> str:
    return cli(["fetch", ticket.ref, "--check", "--context", ticket.context])["status"]


def publish(cli: Cli, ticket: Ticket) -> str:
    with tempfile.TemporaryDirectory() as scratch:
        body = Path(scratch) / "plan.md"
        body.write_text(migrated(ticket), encoding="utf-8")
        report = cli(
            [
                "plan",
                "publish",
                ticket.ref,
                "--body-file",
                str(body),
                "--context",
                ticket.context,
            ]
        )
    (ticket.directory / "pulls.md").unlink(missing_ok=True)
    return report.get("comment", {}).get("action", "published")


def fix(cli: Cli, drift: Drift) -> str:
    ticket = drift.ticket
    if drift.kind == "different":
        cli(["sync", ticket.ref, "--context", ticket.context])
        settled = drift_of(ticket, status_of(cli, ticket))
        if settled is None:
            return "synced: already published upstream"
        if settled.kind != "missing":
            raise RuntimeError(f"still {settled.target} after a sync")
    return publish(cli, ticket)


def reconcile(home: Path, cli: Cli, *, apply: bool) -> tuple[list[Drift], list[str]]:
    """The drift found, and the failures: one line per ticket that could not be read or fixed."""
    drifts: list[Drift] = []
    failures: list[str] = []
    for ticket in remote_tickets(home):
        try:
            drift = drift_of(ticket, status_of(cli, ticket))
        except (RuntimeError, KeyError, json.JSONDecodeError) as error:
            failures.append(f"{ticket.context} {ticket.ref}: check failed: {error}")
            continue
        if drift is None:
            continue
        drifts.append(drift)
        if not apply:
            continue
        try:
            print(f"  {ticket.context} {ticket.ref}: {fix(cli, drift)}")
        except (RuntimeError, KeyError, json.JSONDecodeError) as error:
            failures.append(f"{ticket.context} {ticket.ref}: not fixed: {error}")
    return drifts, failures


def report(drifts: list[Drift]) -> None:
    rows = [("ticket", "drift", "source", "target")] + [
        (f"{d.ticket.context} {d.ticket.ref}", d.kind, d.source, d.target)
        for d in drifts
    ]
    widths = [max(len(row[k]) for row in rows) for k in range(4)]
    for row in rows:
        print("  " + "  ".join(cell.ljust(widths[k]) for k, cell in enumerate(row)))
    counts = {
        kind: sum(d.kind == kind for d in drifts)
        for kind in ("missing", "extra", "different")
    }
    print("  " + ", ".join(f"{count} {kind}" for kind, count in counts.items()))


def main(context: Context) -> str | tuple[Exit, str]:
    home = Path(os.path.expanduser(context.settings["sdlc_home"]))
    cli_path = Path(os.path.expanduser(context.settings["sdlc_cli"]))
    if not home.is_dir():
        raise Unreachable(f"no SDLC home at {home}")
    if not cli_path.is_file():
        raise Unreachable(f"no sdlc.py at {cli_path}")
    probe = subprocess.run(
        [sys.executable, str(cli_path), "plan", "publish", "--help"],
        capture_output=True,
        check=False,
        text=True,
    )
    if probe.returncode != 0:
        raise Unreachable(
            f"{cli_path} has no `plan publish`: install an sdlc that has it"
        )
    drifts, failures = reconcile(home, subprocess_cli(cli_path), apply=context.apply)
    report(drifts)
    for failure in failures:
        print(f"  {failure}", file=sys.stderr)
    if context.settings.get("json"):
        rows = [
            {
                "ticket": f"{d.ticket.context}/{d.ticket.source}/{d.ticket.id}",
                "drift": d.kind,
                "source": d.source,
                "target": d.target,
            }
            for d in drifts
        ]
        Path(context.settings["json"]).write_text(
            json.dumps(rows, indent=2) + "\n", encoding="utf-8"
        )
    if failures:
        return (
            Exit.FAILED,
            f"{len(failures)} ticket(s) failed; re-run after clearing them",
        )
    if not drifts:
        return "no drift: every remote plan is published"
    if not context.apply:
        stale = sum(d.kind == "different" for d in drifts)
        return (
            Exit.FAILED,
            (
                f"{len(drifts) - stale} plan(s) to publish and {stale} mirror(s) "
                "to sync first; re-run with --apply"
            ),
        )
    return f"published {len(drifts)} plan(s)"


if __name__ == "__main__":
    SCRIPT.run(main)
