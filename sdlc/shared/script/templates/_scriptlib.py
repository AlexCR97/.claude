"""Shared helpers for the commands of one script folder.

Written by /sdlc:script from the sdlc plugin's template. Developers may change it;
`/sdlc:script update` compares it with the plugin's current library by LIB_VERSION
and applies only the changes accepted.

Standard library only, so it never adds a dependency to a command.
"""

from __future__ import annotations

import argparse
import getpass
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import webbrowser
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from enum import IntEnum, StrEnum
from pathlib import Path
from typing import Any, Literal, NoReturn, TextIO

LIB_VERSION = "1"


class Exit(IntEnum):
    OK = 0
    FAILED = 1
    USAGE = 2
    UNREACHABLE = 3
    REFUSED = 4
    ABORTED = 130


@dataclass(frozen=True)
class Option:
    """One setting: read from a flag, the environment, the profile or its default."""

    name: str
    prompt: str
    env: str | None = None
    secret: bool = False
    default: Any = None
    required: bool = True


@dataclass(frozen=True)
class ProfileSpec:
    environment: str
    scope: str | None

    def __str__(self) -> str:
        return (
            self.environment
            if self.scope is None
            else f"{self.environment}/{self.scope}"
        )


@dataclass
class Context:
    """What a command's `main` receives."""

    profile: ProfileSpec
    production: bool
    apply: bool
    settings: dict[str, Any]
    secrets: list[str] = field(default_factory=list)
    selection: Selection = field(default_factory=lambda: Selection((), ()))
    profile_dir: Path | None = None
    _probe: Probe | None = field(default=None, repr=False)

    @property
    def probe(self) -> Probe:
        """The checks of a probe; created on first use."""
        if self._probe is None:
            self._probe = Probe(self.selection)
        return self._probe

    def wizard(self, stages: int) -> Wizard:
        """The UI of a wizard of this many stages, writing to the profile's `.env`."""
        if self.profile_dir is None:
            raise UsageError("a wizard needs a profile folder")
        return Wizard(self.profile_dir / ".env", stages, self.add_secret)

    def add_secret(self, value: str) -> None:
        """Mask a value learned during the run, such as one a wizard asked for."""
        if value and value not in self.secrets:
            self.secrets.append(value)

    def mask(self, text: str) -> str:
        return mask(text, self.secrets)

    def confirm(self, question: str) -> None:
        """A y/N gate before an irreversible action: anything but yes aborts the run."""
        print(f"  ? {question} [y/N] ", end="", flush=True)
        try:
            reply = input()
        except EOFError:
            reply = ""
        if not sys.stdin.isatty():
            print()
        if not reply.strip().casefold().startswith("y"):
            raise Aborted(f"declined: {question}")


Main = Callable[[Context], "str | tuple[Exit, str] | None"]
Kind = Literal[
    "one-off",
    "provision",
    "teardown",
    "probe",
    "migrate",
    "reconcile",
    "report",
    "wizard",
]

# The same segments sdlc uses for connection profiles, so a name means the same thing in both.
PRODUCTION_SEGMENTS = frozenset({"prod", "production"})
NON_PRODUCTION_SEGMENTS = frozenset(
    {
        "dev",
        "development",
        "int",
        "integration",
        "qa",
        "test",
        "uat",
        "stage",
        "staging",
        "sandbox",
        "local",
        "localhost",
        "preprod",
        "pre",
    }
)
TRUE_WORDS = frozenset({"1", "true", "yes", "on"})
PROFILE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
PLACEHOLDER = re.compile(r"^<[A-Z0-9_]+>$")


class ScriptError(Exception):
    """Stops a run with its exit code and a one-line reason."""

    code = Exit.FAILED


class UsageError(ScriptError):
    code = Exit.USAGE


class Refused(ScriptError):
    code = Exit.REFUSED


class Unreachable(ScriptError):
    """The target could not be reached, so nothing could be checked or done: inconclusive."""

    code = Exit.UNREACHABLE


class Aborted(ScriptError):
    code = Exit.ABORTED


class PreconditionFailed(Unreachable):
    """A precondition check did not pass, so no later check would mean anything."""


# Errors that mean the target was never reached, whichever client raised them.
# An HTTPError is a URLError too, but the target answered: it is caught first.
TRANSPORT_ERRORS: tuple[type[BaseException], ...] = (
    ConnectionError,
    TimeoutError,
    urllib.error.URLError,
    socket.gaierror,
)


class MaskingStream:
    """Wraps stdout or stderr so nothing this process prints shows a secret.

    A child process that inherits the streams writes past it: capture a child's
    output and print it instead.
    """

    def __init__(self, stream: TextIO, secrets: list[str]) -> None:
        self._stream = stream
        self._secrets = secrets

    def write(self, text: str) -> int:
        self._stream.write(mask(text, self._secrets))
        return len(text)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._stream, name)


class Status(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    WARN = "WARN"
    ERROR = "ERROR"
    SKIPPED = "SKIPPED"


class CheckFailed(Exception):
    """Raised by a check that saw something wrong: the check fails, with this as its detail."""


MISSING: Any = object()


@dataclass
class CheckResult:
    id: str
    group: str
    status: Status
    gating: bool
    label: str | None = None
    item: str | None = None
    observed: Any = None
    expected: Any = None
    detail: str = ""
    duration_ms: int = 0

    @property
    def value(self) -> Any:
        """What the check observed, for a later check that needs it."""
        return self.observed

    @property
    def passed(self) -> bool:
        return self.status in (Status.PASS, Status.WARN)


@dataclass(frozen=True)
class Selection:
    """The checks `--only` (ids or groups) and `--item` let run; empty means all."""

    only: tuple[str, ...]
    items: tuple[str, ...]

    def wants(self, id: str, group: str, item: str | None) -> bool:
        if self.only and id not in self.only and group not in self.only:
            return False
        return not (self.items and item is not None and item not in self.items)


class Probe:
    """Named checks, grouped into claims, each with what it observed and expected."""

    RETRIES = 2
    RETRY_DELAY = 0.5

    def __init__(self, selection: Selection | None = None) -> None:
        self.selection = selection or Selection((), ())
        self.results: list[CheckResult] = []

    def check(
        self,
        id: str,
        run: Callable[[], Any],
        *,
        group: str = "checks",
        label: str | None = None,
        item: str | None = None,
        expected: Any = MISSING,
        needs: tuple[str, ...] | list[str] = (),
        gating: bool = True,
        severity: Literal["fail", "warn"] = "fail",
        precondition: bool = False,
    ) -> CheckResult:
        """Run one check. Without `expected`, a truthy observation passes; a callable `expected` is a predicate.

        An ERROR (the check could not run) is retried; a FAIL never is. A precondition that does not
        pass stops the probe.
        """
        result = CheckResult(
            id,
            group,
            Status.SKIPPED,
            gating,
            label,
            item,
            None,
            _expectation(expected),
        )
        if not self.selection.wants(id, group, item):
            result.detail = "not selected"
            return result
        done = {earlier.id: earlier for earlier in self.results}
        unmet = [need for need in needs if need not in done or not done[need].passed]
        if unmet:
            result.detail = f"needs {', '.join(unmet)}"
            self.results.append(result)
            return result
        started = time.monotonic()
        for attempt in range(1 + self.RETRIES):
            if attempt:
                time.sleep(self.RETRY_DELAY)
            result.detail = ""
            try:
                result.observed = run()
                if expected is MISSING:
                    ok = bool(result.observed)
                elif callable(expected):
                    ok = bool(expected(result.observed))
                else:
                    ok = result.observed == expected
                result.status = Status.PASS if ok else Status.FAIL
            except (CheckFailed, urllib.error.HTTPError) as failure:
                result.status, result.detail = Status.FAIL, str(failure)
            # Whatever a check raises means it could not run: ERROR, never FAIL.
            except Exception as error:  # noqa: BLE001
                result.status, result.detail = (
                    Status.ERROR,
                    f"{type(error).__name__}: {error}",
                )
            if result.status is not Status.ERROR:
                break
        result.duration_ms = int((time.monotonic() - started) * 1000)
        if result.status is Status.FAIL and severity == "warn":
            result.status = Status.WARN
        self.results.append(result)
        if precondition and result.status is not Status.PASS:
            raise PreconditionFailed(
                f"precondition {id} did not pass: {result.detail or result.status}"
            )
        return result

    def verdicts(self) -> dict[str, Status]:
        """One verdict per group: FAIL over ERROR over SKIPPED over PASS.

        Gating checks decide it; a group of info checks only is judged on those.
        """
        groups: dict[str, list[CheckResult]] = {}
        for result in self.results:
            groups.setdefault(result.group, []).append(result)
        verdicts: dict[str, Status] = {}
        for group, results in groups.items():
            statuses = {result.status for result in results if result.gating} or {
                result.status for result in results
            }
            if Status.FAIL in statuses:
                verdicts[group] = Status.FAIL
            elif Status.ERROR in statuses:
                verdicts[group] = Status.ERROR
            elif Status.SKIPPED in statuses:
                verdicts[group] = Status.SKIPPED
            else:
                verdicts[group] = Status.PASS
        return verdicts

    def outcome(self) -> tuple[Exit, str]:
        total = len(self.results)
        if not total:
            return Exit.FAILED, "no checks ran"
        gating = [result for result in self.results if result.gating]
        failed = sum(result.status is Status.FAIL for result in gating)
        errors = sum(result.status is Status.ERROR for result in gating)
        if failed:
            return Exit.FAILED, f"{failed} of {total} checks failed"
        if errors:
            return Exit.UNREACHABLE, f"{errors} of {total} checks could not run"
        # A gating check that never ran proved nothing, so the probe cannot pass.
        skipped = sum(result.status is Status.SKIPPED for result in gating)
        if skipped:
            return Exit.UNREACHABLE, f"{skipped} of {total} checks skipped"
        passed = sum(result.passed for result in self.results)
        warned = sum(result.status is Status.WARN for result in self.results)
        return Exit.OK, f"{passed} of {total} checks passed" + (
            f", {warned} with a warning" if warned else ""
        )

    def finish(self) -> tuple[Exit, str]:
        """The probe's result, for `main` to return; the run prints the report."""
        return self.outcome()

    def evidence(self, code: Exit) -> dict[str, Any]:
        return {
            "result": code.name,
            "exit": code.value,
            "groups": {
                group: str(verdict) for group, verdict in self.verdicts().items()
            },
            "checks": [
                {
                    "id": result.id,
                    "label": result.label,
                    "group": result.group,
                    "item": result.item,
                    "status": str(result.status),
                    "gating": result.gating,
                    "observed": result.observed,
                    "expected": result.expected,
                    "detail": result.detail,
                    "duration_ms": result.duration_ms,
                }
                for result in self.results
            ],
        }

    def report(self) -> None:
        """Print the results table and a verdict per group."""
        rows = [("STATUS", "GROUP", "CHECK", "OBSERVED", "EXPECTED", "MS")]
        for result in self.results:
            shown = (
                result.id
                if result.item is None or result.item in result.id
                else f"{result.id}[{result.item}]"
            )
            expected = "" if result.expected is None else _short(result.expected)
            rows.append(
                (
                    result.status,
                    result.group,
                    shown,
                    _short(result.detail or result.observed),
                    expected,
                    str(result.duration_ms),
                )
            )
        widths = [
            max(len(str(row[index])) for row in rows) for index in range(len(rows[0]))
        ]
        for row in rows:
            print(
                "  ".join(
                    str(cell).ljust(width)
                    for cell, width in zip(row, widths, strict=True)
                ).rstrip()
            )
        print("Groups:")
        for group, verdict in self.verdicts().items():
            print(f"  {group}: {verdict}")


def wait_until(
    condition: Callable[[], Any], *, timeout: float, interval: float = 2.0
) -> Any:
    """Poll `condition` until it returns something truthy, and return that.

    For a fact that settles on its own, such as a job finishing; inside a check, the
    deadline passing fails the check. `--wait` reruns a whole probe instead.
    """
    deadline = time.monotonic() + timeout
    while True:
        value = condition()
        if value:
            return value
        if time.monotonic() + interval > deadline:
            raise CheckFailed(f"still not true after {timeout:g}s")
        time.sleep(interval)


def _expectation(expected: Any) -> Any:
    """What a check expected, as the report and the evidence show it."""
    if expected is MISSING:
        return None
    if callable(expected):
        name = getattr(expected, "__name__", "<lambda>")
        return "a predicate" if name == "<lambda>" else name
    return expected


def _short(value: Any, limit: int = 40) -> str:
    text = value if isinstance(value, str) else json.dumps(value, default=str)
    text = text or "-"
    return text if len(text) <= limit else text[: limit - 3] + "..."


class Wizard:
    """Walks a human through steps only they can take, one stage on screen at a time.

    Ported from the wizard of mattpocock-skills (`/wizard`), whose UX it keeps: a banner,
    numbered stages, browser hand-offs, values captured back into the profile's `.env`
    and offered again on a re-run, and a closing list of what is still to do by hand.
    """

    def __init__(
        self, env_file: Path, stages: int, add_secret: Callable[[str], None]
    ) -> None:
        self.env_file = env_file
        self.stages = stages
        self._add_secret = add_secret
        self._index = 0
        self._tty = sys.stdout.isatty()
        self._colour = self._tty and "NO_COLOR" not in os.environ
        self.written_env: list[str] = []
        self.written_secrets: list[str] = []
        self.skipped: list[str] = []

    def _style(self, code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self._colour else text

    def _clear(self) -> None:
        # Only on a terminal, so a piped log keeps every stage.
        if self._tty:
            print("\033[2J\033[3J\033[H", end="", flush=True)

    def banner(self, title: str) -> None:
        self._clear()
        print(f"\n{self._style('1;34', '  ' + title)}")
        print(self._style("2", f"  {self.stages} stages") + "\n")
        self.note("You drive the browser; this wizard tells you exactly what to do and")
        self.note(
            "captures the values you copy back. Stop any time with Ctrl-C and re-run"
        )
        self.note("later, since it remembers values already saved.")
        self.pause("Ready to start?")

    def stage(self, name: str) -> None:
        self._clear()
        self._index += 1
        print(
            "\n" + self._style("1;34", f"> Stage {self._index}/{self.stages} - {name}")
        )

    def say(self, text: str) -> None:
        print(f"  {text}")

    def step(self, text: str) -> None:
        print(f"  {self._style('34', '*')} {text}")

    def note(self, text: str) -> None:
        print(f"  {self._style('2', text)}")

    def warn(self, text: str) -> None:
        print(f"  {self._style('33', '! ' + text)}")

    def open_url(self, url: str) -> None:
        print(f"  {self._style('32', '-> opening')} {url}")
        try:
            # WSL has no browser of its own; wslview hands the URL to Windows.
            if shutil.which("wslview"):
                opened = subprocess.run(["wslview", url], check=False).returncode == 0
            else:
                opened = webbrowser.open(url)
        except OSError:
            opened = False
        if not opened:
            self.warn(f"couldn't open a browser, so visit it manually: {url}")

    def pause(self, message: str = "Press Enter to continue") -> None:
        print(f"  {self._style('2', message)} ", end="", flush=True)
        try:
            input()
        except EOFError:
            print()

    def confirm(self, question: str) -> bool:
        print(f"  {self._style('33', '? ' + question)} [y/N] ", end="", flush=True)
        try:
            return input().strip().casefold().startswith("y")
        except EOFError:
            print()
            return False

    def ask(self, key: str, prompt: str) -> str:
        """Visible input; Enter keeps the value already saved under `key`."""
        current = _read_env(self.env_file).get(key, "")
        hint = f" {self._style('2', '[Enter keeps current]')}" if current else ""
        try:
            value = input(f"  {self._style('1', prompt)}{hint} ").strip()
        except EOFError as error:
            print()
            raise Aborted(f"no input for {key}") from error
        return value or current

    def ask_secret(self, key: str, prompt: str) -> str:
        """Hidden input; Enter keeps the value already saved under `key`."""
        current = _read_env(self.env_file).get(key, "")
        hint = " [Enter keeps current]" if current else ""
        # getpass reads the console, not a piped stdin, so a piped run reads stdin.
        read = getpass.getpass if sys.stdin.isatty() else input
        try:
            value = read(f"  {prompt}{hint} ").strip()
        except EOFError as error:
            print()
            raise Aborted(f"no input for {key}") from error
        value = value or current
        self._add_secret(value)
        return value

    def write_env(self, key: str, value: str) -> None:
        """Upsert `key` into the profile's `.env`; a new file is readable by its owner only."""
        if "\n" in value or ("'" in value and '"' in value):
            raise UsageError(
                f"{key} holds a newline or both quote kinds: write it by hand"
            )
        quote = '"' if "'" in value else "'"
        self.env_file.parent.mkdir(parents=True, exist_ok=True)
        if not self.env_file.exists():
            os.close(os.open(self.env_file, os.O_CREAT | os.O_WRONLY, 0o600))
        lines = [
            line
            for line in self.env_file.read_text(encoding="utf-8").splitlines()
            if not line.startswith(f"{key}=")
        ]
        lines.append(f"{key}={quote}{value}{quote}")
        self.env_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.written_env.append(key)
        print(f"  {self._style('32', 'ok wrote')} {key} -> {self.env_file}")

    def _gh_ready(self) -> bool:
        if not shutil.which("gh"):
            return False
        status = subprocess.run(
            ["gh", "auth", "status"], capture_output=True, check=False
        )
        return status.returncode == 0

    def set_secret(self, name: str, value: str) -> None:
        """Set a GitHub Actions secret of the current repository through `gh`."""
        self._add_secret(value)
        if self._gh_ready():
            done = subprocess.run(
                ["gh", "secret", "set", name],
                input=value,
                text=True,
                capture_output=True,
                check=False,
            )
            if done.returncode == 0:
                self.written_secrets.append(name)
                print(f"  {self._style('32', 'ok set')} GitHub secret {name}")
                return
        self.skipped.append(
            f"GitHub secret {name} (set it by hand: gh secret set {name})"
        )
        self.warn(f"skipped GitHub secret {name}: gh not ready; set it later")

    def set_var(self, name: str, value: str) -> None:
        """Set a GitHub Actions variable of the current repository through `gh`."""
        if self._gh_ready():
            done = subprocess.run(
                ["gh", "variable", "set", name, "--body", value],
                capture_output=True,
                check=False,
            )
            if done.returncode == 0:
                print(f"  {self._style('32', 'ok set')} GitHub variable {name}")
                return
        self.skipped.append(f"GitHub variable {name}")
        self.warn(f"skipped GitHub variable {name}: gh not ready; set it later")

    def finish(self) -> str:
        """Close with what was written and what is still manual; the run's Result detail."""
        self._clear()
        print(f"\n{self._style('1;32', '  Setup complete')}")
        if self.written_env:
            self.note(
                f"wrote {len(self.written_env)} value(s) to {self.env_file}: "
                + ", ".join(self.written_env)
            )
        if self.written_secrets:
            self.note(
                f"set {len(self.written_secrets)} GitHub secret(s): "
                + ", ".join(self.written_secrets)
            )
        if self.skipped:
            print()
            self.warn("still to do by hand:")
            for item in self.skipped:
                self.note(f"  - {item}")
        print()
        manual = f"; {len(self.skipped)} left to do by hand" if self.skipped else ""
        return f"{self._index} of {self.stages} stages done{manual}"


@dataclass
class ProfileFiles:
    """What a profile's folders hold, the scope level layered over the environment's."""

    dotenv: dict[str, str]
    document: dict[str, Any]

    @classmethod
    def read(cls, root: Path, profile: ProfileSpec) -> ProfileFiles:
        levels = [root / "profiles" / profile.environment]
        if profile.scope is not None:
            levels.append(levels[0] / profile.scope)
        files = cls({}, {})
        for directory in levels:
            files.dotenv.update(_read_env(directory / ".env"))
            files.document.update(_read_json(directory / "profile.json"))
        return files


class Script:
    """A command: its kind, its settings, and the run that wraps its `main`."""

    def __init__(
        self,
        *,
        kind: Kind,
        description: str,
        options: list[Option],
        writes: bool,
        interactive: bool = False,
        root: Path | None = None,
    ) -> None:
        self.kind = kind
        self.description = description
        self.options = options
        self.writes = writes
        self.interactive = interactive
        self.root = root or Path(sys.argv[0]).resolve().parent

    def run(self, main: Main, argv: list[str] | None = None) -> None:
        # Kept before any redirection, for evidence written to stdout.
        self._stdout = sys.stdout
        try:
            args = self._parser().parse_args(argv)
            if getattr(args, "json", None) == "-":
                sys.stdout = sys.stderr
            code, detail = self._run(main, args)
        except ScriptError as error:
            code, detail = error.code, str(error)
        except KeyboardInterrupt:
            code, detail = Exit.ABORTED, "interrupted"
        except urllib.error.HTTPError as error:
            code, detail = Exit.FAILED, f"{type(error).__name__}: {error}"
        except TRANSPORT_ERRORS as error:
            code, detail = Exit.UNREACHABLE, f"{type(error).__name__}: {error}"
        # Every run ends in one Result line, whatever failed.
        except Exception as error:  # noqa: BLE001
            code, detail = Exit.FAILED, f"{type(error).__name__}: {error}"
        print(f"Result: {code.name} (exit {code.value}): {detail}")
        sys.exit(code.value)

    def _run(self, main: Main, args: argparse.Namespace) -> tuple[Exit, str]:
        profile = _profile_spec(args.profile)
        apply = bool(getattr(args, "apply", False))
        files = ProfileFiles.read(self.root, profile)
        declared = (
            os.environ.get("PRODUCTION", ""),
            files.dotenv.get("PRODUCTION", ""),
        )
        production = is_production(
            profile.environment,
            any(value.strip().casefold() in TRUE_WORDS for value in declared),
        )
        if self.writes:
            mode = "apply" if apply else "plan"
        else:
            mode = "guided" if self.kind == "wizard" else "read"
        print(
            f"Profile: {profile} ({'production' if production else 'non-production'}); mode: {mode}"
        )
        settings = self._settings(files, args)
        secrets = [
            str(settings[option.name])
            for option in self.options
            if option.secret and settings[option.name]
        ]
        sys.stdout = MaskingStream(sys.stdout, secrets)
        sys.stderr = MaskingStream(sys.stderr, secrets)
        if apply and production and not args.confirm_production:
            raise Refused(
                f"{profile.environment} is production: add --confirm-production to write there"
            )

        def context() -> Context:
            selection = Selection(
                tuple(getattr(args, "only", None) or ()),
                tuple(getattr(args, "item", None) or ()),
            )
            return Context(
                profile,
                production,
                apply,
                settings,
                secrets,
                selection,
                profile_dir=self.root / "profiles" / str(profile),
            )

        if self.kind != "probe":
            return _outcome(main(context()))
        return self._run_probe(main, context, args, production)

    def _run_probe(
        self,
        main: Main,
        make: Callable[[], Context],
        args: argparse.Namespace,
        production: bool,
    ) -> tuple[Exit, str]:
        """Run the probe, again every interval while `--wait` allows, then report the last run."""
        deadline = time.monotonic() + args.wait if args.wait else None
        attempt = 0
        while True:
            attempt += 1
            current = make()
            try:
                code, detail = _outcome(main(current))
            except PreconditionFailed as stopped:
                code, detail = stopped.code, str(stopped)
            if code is Exit.OK or deadline is None:
                break
            if time.monotonic() + args.wait_interval > deadline:
                detail = f"{detail}; still failing after waiting {args.wait:g}s"
                break
            print(
                f"  attempt {attempt}: {code.name} ({detail}); again in {args.wait_interval:g}s"
            )
            time.sleep(args.wait_interval)
        probe = current.probe
        probe.report()
        if args.json:
            evidence = {
                "profile": str(current.profile),
                "production": production,
                **probe.evidence(code),
            }
            text = current.mask(json.dumps(evidence, indent=2, default=str))
            if args.json == "-":
                self._stdout.write(text + "\n")
            else:
                Path(args.json).write_text(text + "\n", encoding="utf-8")
        return code, detail

    def _parser(self) -> argparse.ArgumentParser:
        parser = _Parser(description=self.description)
        parser.add_argument(
            "--profile", required=True, help="<environment>[/<scope>] under profiles/"
        )
        if self.writes:
            parser.add_argument(
                "--apply", action="store_true", help="write; without it, only plan"
            )
            parser.add_argument(
                "--confirm-production",
                action="store_true",
                help="also needed to --apply on production",
            )
        if self.kind == "probe":
            parser.add_argument(
                "--only",
                action="append",
                help="run only this check id or group; repeatable",
            )
            parser.add_argument(
                "--item",
                action="append",
                help="run only this item's checks; repeatable",
            )
            parser.add_argument(
                "--json",
                nargs="?",
                const="-",
                metavar="PATH",
                help="write the checks as JSON evidence to PATH, or alone to stdout",
            )
            parser.add_argument(
                "--wait",
                type=float,
                metavar="SECONDS",
                help="run again until it passes or this ends",
            )
            parser.add_argument(
                "--wait-interval",
                type=float,
                default=5.0,
                metavar="SECONDS",
                help="between runs",
            )
        for option in self.options:
            # A secret never travels in a flag; a structured setting lives in profile.json.
            if not option.secret and option.env is not None:
                parser.add_argument(
                    f"--{option.name.replace('_', '-')}",
                    dest=f"option_{option.name}",
                    help=option.prompt,
                )
        return parser

    def _settings(
        self, files: ProfileFiles, args: argparse.Namespace
    ) -> dict[str, Any]:
        """Flag, then process environment, then profile `.env` files, then `profile.json`, then default."""
        names = {option.name for option in self.options}
        unknown = sorted(key for key in files.document if key not in names)
        if unknown:
            raise UsageError(f"unknown key in profile.json: {', '.join(unknown)}")
        values: dict[str, Any] = {}
        for option in self.options:
            flag = (
                None if option.secret else getattr(args, f"option_{option.name}", None)
            )
            if flag is not None:
                values[option.name] = flag
            elif option.env and option.env in os.environ:
                values[option.name] = os.environ[option.env]
            elif option.env and option.env in files.dotenv:
                values[option.name] = files.dotenv[option.env]
            elif option.name in files.document:
                values[option.name] = files.document[option.name]
            else:
                values[option.name] = option.default
            if (
                self.interactive
                and sys.stdin.isatty()
                and option.required
                and values[option.name] in (None, "")
            ):
                read = getpass.getpass if option.secret else input
                values[option.name] = read(f"  {option.prompt} ").strip()
        self._check_settings(values)
        return values

    def _check_settings(self, values: dict[str, Any]) -> None:
        missing = [
            option.env or option.name
            for option in self.options
            if option.required and values[option.name] in (None, "")
        ]
        if missing:
            raise UsageError(f"missing setting {', '.join(missing)}")
        placeholders = [
            path
            for name, value in values.items()
            for path in _placeholders(value, name)
        ]
        if placeholders:
            raise UsageError(f"placeholders left: {', '.join(placeholders)}")


class _Parser(argparse.ArgumentParser):
    """Turns a bad command line into USAGE, so even that run ends in a Result line."""

    def error(self, message: str) -> NoReturn:
        raise UsageError(message)


def _outcome(returned: str | tuple[Exit, str] | None) -> tuple[Exit, str]:
    return returned if isinstance(returned, tuple) else (Exit.OK, returned or "done")


def mask(text: str, secrets: list[str]) -> str:
    """Replace every secret of 4 or more characters, longest first, with ***."""
    for secret in sorted(secrets, key=len, reverse=True):
        if len(secret) >= 4:
            text = text.replace(secret, "***")
    return text


def is_production(environment: str, declared: bool = False) -> bool:
    """Production unless the name proves otherwise; a declaration can force it on, never off."""
    if declared:
        return True
    segments = [part for part in re.split(r"[-_.]", environment.casefold()) if part]
    recognised = False
    index = 0
    while index < len(segments):
        if segments[index] == "pre" and segments[index + 1 : index + 2] == ["prod"]:
            recognised = True
            index += 2
            continue
        if segments[index] in PRODUCTION_SEGMENTS:
            return True
        recognised = recognised or segments[index] in NON_PRODUCTION_SEGMENTS
        index += 1
    return not recognised


def _profile_spec(text: str) -> ProfileSpec:
    parts = text.split("/")
    if len(parts) > 2 or not all(PROFILE_NAME.match(part) for part in parts):
        raise UsageError(
            f"--profile must be <environment>[/<scope>], each a plain folder name: {text}"
        )
    return ProfileSpec(parts[0], parts[1] if len(parts) == 2 else None)


def _placeholders(value: Any, path: str) -> list[str]:
    if isinstance(value, str):
        return [path] if PLACEHOLDER.match(value) else []
    if isinstance(value, Mapping):
        return [
            found
            for key, item in value.items()
            for found in _placeholders(item, f"{path}.{key}")
        ]
    if isinstance(value, list):
        return [
            found
            for index, item in enumerate(value)
            for found in _placeholders(item, f"{path}[{index}]")
        ]
    return []


def _read_env(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = _unquote(value.strip())
    return values


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        return value[1:-1]
    return value


def _read_json(path: Path) -> Mapping[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))
