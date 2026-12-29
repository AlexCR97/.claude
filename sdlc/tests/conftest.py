"""One seam: the `sdlc.py` command line, run as a subprocess against a scratch SDLC_HOME."""

import base64
import json
import os
import subprocess
import sys
import textwrap
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest

SDLC = Path(__file__).resolve().parents[1] / "shared" / "sdlc.py"


@dataclass
class Result:
    code: int
    out: str
    err: str

    @property
    def json(self) -> dict:
        return json.loads(self.out)


@pytest.fixture
def sdlc_home(tmp_path: Path) -> Path:
    return tmp_path / "sdlc-home"


@pytest.fixture
def run_cli(sdlc_home: Path):
    def run(
        *argv: str,
        cwd: Path | None = None,
        home: Path | None = None,
        env: dict[str, str] | None = None,
    ) -> Result:
        completed = subprocess.run(
            [sys.executable, str(SDLC), *argv],
            check=False,
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env={**os.environ, "SDLC_HOME": str(home or sdlc_home), **(env or {})},
        )
        return Result(completed.returncode, completed.stdout, completed.stderr)

    return run


@pytest.fixture
def write_config(sdlc_home: Path):
    """Write a config file at a path relative to the SDLC home; a dict becomes JSON, a string is written as is."""

    def write(relative: str, content: dict | str) -> Path:
        path = sdlc_home / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        text = content if isinstance(content, str) else json.dumps(content)
        path.write_text(text, encoding="utf-8")
        return path

    return write


@pytest.fixture
def write_profile(sdlc_home: Path):
    """
    Write a connection directory into the connections home of the scratch SDLC
    home: its `connection.json`, its `instructions.md` when `instructions` is
    given, and its `.env` when `secrets` is given. `raw` replaces the generated
    `connection.json` text, `extra` adds keys to it, and `descriptor=False`
    leaves it out. The connection names `surface` (its own name by default),
    written with `kind` and `specs` unless it exists; `kind=None` names no
    surface. Returns the connection directory.
    """

    def write(
        name: str,
        secrets: str | None = None,
        *,
        kind: str | None = "rest",
        surface: str | None = None,
        production: object = None,
        env_file: Path | str | None = None,
        specs: list[str] | None = None,
        keywords: list[str] | None = None,
        public: dict[str, str] | None = None,
        extra: dict | None = None,
        instructions: str | None = None,
        raw: str | None = None,
        descriptor: bool = True,
    ) -> Path:
        directory = sdlc_home / ".connections" / name
        directory.mkdir(parents=True, exist_ok=True)
        if descriptor:
            if raw is None:
                content: dict = {}
                if kind is not None:
                    surface_name = surface or name
                    content["surface"] = surface_name
                    surface_directory = sdlc_home / ".surfaces" / surface_name
                    if not (surface_directory / "surface.json").exists():
                        surface_directory.mkdir(parents=True, exist_ok=True)
                        described: dict = {"kind": kind}
                        if specs is not None:
                            described["specs"] = specs
                        (surface_directory / "surface.json").write_text(
                            json.dumps(described, indent=2), encoding="utf-8"
                        )
                if production is not None:
                    content["production"] = production
                if env_file is not None:
                    content["env_file"] = str(env_file)
                if keywords is not None:
                    content["keywords"] = keywords
                if public:
                    content["public"] = public
                content.update(extra or {})
                raw = json.dumps(content, indent=2)
            (directory / "connection.json").write_text(raw, encoding="utf-8")
        if instructions is not None:
            (directory / "instructions.md").write_text(instructions, encoding="utf-8")
        if secrets is not None:
            (directory / ".env").write_text(secrets, encoding="utf-8")
        return directory

    return write


@pytest.fixture
def write_surface(sdlc_home: Path):
    """
    Write a surface directory into `.surfaces/` of the scratch SDLC home: its
    `surface.json` from `descriptor` (a dict, or a string written as is; None
    leaves it out) and its `instructions.md` when `instructions` is given.
    Returns the surface directory.
    """

    def write(
        name: str,
        descriptor: dict | str | None,
        *,
        instructions: str | None = None,
    ) -> Path:
        directory = sdlc_home / ".surfaces" / name
        directory.mkdir(parents=True, exist_ok=True)
        if descriptor is not None:
            text = (
                descriptor
                if isinstance(descriptor, str)
                else json.dumps(descriptor, indent=2)
            )
            (directory / "surface.json").write_text(text, encoding="utf-8")
        if instructions is not None:
            (directory / "instructions.md").write_text(instructions, encoding="utf-8")
        return directory

    return write


@pytest.fixture
def write_environment(sdlc_home: Path):
    """
    Write an environment directory into `.environments/` of the scratch SDLC
    home: its `environment.json` from `descriptor` (a dict, or a string written
    as is; None leaves it out) and its `instructions.md` when `instructions` is
    given. Returns the environment directory.
    """

    def write(
        name: str,
        descriptor: dict | str | None,
        *,
        instructions: str | None = None,
    ) -> Path:
        directory = sdlc_home / ".environments" / name
        directory.mkdir(parents=True, exist_ok=True)
        if descriptor is not None:
            text = (
                descriptor
                if isinstance(descriptor, str)
                else json.dumps(descriptor, indent=2)
            )
            (directory / "environment.json").write_text(text, encoding="utf-8")
        if instructions is not None:
            (directory / "instructions.md").write_text(instructions, encoding="utf-8")
        return directory

    return write


@pytest.fixture
def make_ticket(sdlc_home: Path):
    def make(namespace: str, product: str, source: str, ticket_id: str) -> Path:
        directory = sdlc_home / namespace / product / source / ticket_id
        directory.mkdir(parents=True)
        return directory

    return make


GH_STUB = textwrap.dedent(
    """
    import base64, json, re, sys, time
    from pathlib import Path

    here = Path(__file__).parent
    args = sys.argv[1:]
    calls = here / "calls.jsonl"
    with calls.open("a", encoding="utf-8") as log:
        log.write(json.dumps(args) + chr(10))

    routes = json.loads((here / "routes.json").read_text(encoding="utf-8"))

    def endpoint(arguments):
        rest = arguments[1:]
        skip = False
        for argument in rest:
            if skip:
                skip = False
            elif argument in ("-H", "-X", "--method", "--input"):
                skip = True
            elif not argument.startswith("-"):
                return argument
        return ""

    def flag(name):
        return args[args.index(name) + 1] if name in args else ""

    if "--input" in args:
        sent = Path(flag("--input")).read_text(encoding="utf-8")
        with (here / "inputs.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps({"args": args, "input": json.loads(sent)}) + chr(10))

    if args[:2] in (["issue", "comment"], ["pr", "comment"]) and "--body-file" in args:
        body_file = Path(flag("--body-file"))
        attached = [args[i + 1] for i, a in enumerate(args) if a == "--attach"]
        with (here / "sent.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps({
                "args": args,
                "body": body_file.read_text(encoding="utf-8"),
                "attached": attached,
                "found": [
                    (Path.cwd() / a.split("#")[0]).is_file() for a in attached
                ],
            }) + chr(10))

    if args[:1] == ["--version"]:
        route = routes.get("--version", {"stdout": "gh version 2.108.0 (2026-12-16)" + chr(10)})
    elif args[:2] in (["issue", "comment"], ["pr", "comment"]):
        path = " ".join(args[:3]) + " " + flag("--repo")
        route = routes.get(path, {"stderr": "stub has no route for " + path, "code": 1})
    elif args[:2] == ["auth", "status"]:
        route = routes.get("auth status", {"stderr": "Logged in to github.com"})
    elif args[:2] in (["pr", "list"], ["pr", "view"]):
        target = flag("--repo") + " " + flag("--head") if args[1] == "list" else args[2]
        path = "pr " + args[1] + " " + target
        route = routes.get(path, {"stderr": "stub has no route for " + path, "code": 1})
    elif args[:1] == ["api"]:
        path = endpoint(args)
        method = flag("-X") or flag("--method")
        if method and method + " " + path in routes:
            path = method + " " + path
        operation = re.search(
            "(?:query|mutation) (" + chr(92) + "w+)",
            " ".join(a for a in args if a.startswith("query=")),
        )
        if path == "graphql" and operation and "graphql " + operation[1] in routes:
            path = "graphql " + operation[1]
        route = routes.get(path, {"stderr": "stub has no route for " + path, "code": 1})
    else:
        route = {"stderr": "stub does not handle: " + " ".join(args), "code": 1}

    if isinstance(route, list):
        counter = here / "counter.json"
        seen = json.loads(counter.read_text()) if counter.exists() else {}
        key = path if args[:1] == ["api"] else endpoint(args)
        index = seen.get(key, 0)
        seen[key] = index + 1
        counter.write_text(json.dumps(seen))
        route = route[min(index, len(route) - 1)]

    if "into" in route and route.get("code", 0) == 0:
        # A write that lands changes what the listing it belongs to answers next.
        listing = routes[route["into"]]
        items = json.loads(listing["stdout"])
        written = json.loads(route.get("written") or route["stdout"])
        items = [item for item in items if item.get("id") != written.get("id")]
        items.append(written)
        items.sort(key=lambda item: item.get("id", 0))
        listing["stdout"] = json.dumps(items)
        (here / "routes.json").write_text(json.dumps(routes), encoding="utf-8")

    time.sleep(route.get("sleep", 0))
    body = route.get("stdout", "")
    if "--slurp" in args and body:
        body = json.dumps([json.loads(body)])
    if "stdout_b64" in route:
        sys.stdout.buffer.write(base64.b64decode(route["stdout_b64"]))
    else:
        sys.stdout.write(body)
    sys.stderr.write(route.get("stderr", ""))
    sys.exit(route.get("code", 0))
    """
)


class GhStub:
    """
    A fake `gh` on PATH: answers `api <path>` from registered routes and logs every call.

    `pr list` is routed as `pr list {--repo} {--head}`, and `pr view <url>` as `pr view {url}`.
    A call with `-X <method>` takes the route `{method} {path}` when one is registered,
    and the JSON body of a call with `--input` is logged for `inputs`.
    """

    def __init__(self, directory: Path):
        self.directory = directory
        self.routes: dict = {}
        directory.mkdir()
        (directory / "stub.py").write_text(GH_STUB, encoding="utf-8")
        python = f'"{sys.executable}" "{directory / "stub.py"}"'
        if sys.platform == "win32":
            script = f"@echo off\r\n{python} %*\r\n"
            (directory / "gh.cmd").write_bytes(script.encode("utf-8"))
        else:
            launcher = directory / "gh"
            launcher.write_text(f'#!/bin/sh\nexec {python} "$@"\n', encoding="utf-8")
            launcher.chmod(0o755)
        self.save()

    def save(self) -> None:
        (self.directory / "routes.json").write_text(
            json.dumps(self.routes), encoding="utf-8"
        )

    def route(self, path: str, answer: object) -> None:
        # Read the routes back first: a write the stub answered has merged its
        # payload into a listing on disk, which a stale copy here would undo.
        self.routes = json.loads((self.directory / "routes.json").read_text("utf-8"))
        self.routes[path] = answer
        self.save()

    def respond(self, path: str, payload: object) -> None:
        self.route(path, {"stdout": json.dumps(payload)})

    def respond_bytes(self, path: str, content: bytes) -> None:
        self.route(path, {"stdout_b64": base64.b64encode(content).decode()})

    def fail(self, path: str, message: str, code: int = 1) -> None:
        self.route(path, {"stderr": message, "code": code})

    def hang(self, path: str, seconds: float) -> None:
        self.route(path, {"sleep": seconds})

    def respond_writing(self, route: str, listing: str, payload: dict) -> None:
        """Answer `route` with `payload`, and from then on list it under `listing`, replacing an item with its id."""
        self.route(route, {"stdout": json.dumps(payload), "into": listing})

    def respond_writing_in_turn(
        self, route: str, listing: str, *payloads: dict
    ) -> None:
        """As `respond_writing`, answering each call with the next payload."""
        self.route(
            route,
            [{"stdout": json.dumps(payload), "into": listing} for payload in payloads],
        )

    def respond_commenting(
        self, route: str, listing: str, url: str, written: dict
    ) -> None:
        """Answer an `issue comment` or `pr comment` route by printing `url`, and from then on list `written` under `listing`."""
        self.route(
            route, {"stdout": url + "\n", "written": json.dumps(written), "into": listing}
        )

    @property
    def sent(self) -> list[dict]:
        """Each `issue comment` or `pr comment` call: its arguments, the body it sent, what it attached and whether each attachment was found."""
        log = self.directory / "sent.jsonl"
        if not log.is_file():
            return []
        return [json.loads(line) for line in log.read_text("utf-8").splitlines()]

    def respond_in_turn(self, path: str, *payloads: object) -> None:
        """Answer each call with the next payload, repeating the last one."""
        self.route(path, [{"stdout": json.dumps(payload)} for payload in payloads])

    @property
    def inputs(self) -> list[dict]:
        """Each `--input` body a call sent, with the call's arguments, in order."""
        log = self.directory / "inputs.jsonl"
        if not log.is_file():
            return []
        return [json.loads(line) for line in log.read_text("utf-8").splitlines()]

    def fail_then_respond(self, path: str, message: str, payload: object) -> None:
        self.route(
            path,
            [
                {"stderr": message, "code": 1},
                {"stdout": json.dumps(payload)},
            ],
        )

    @property
    def calls(self) -> list[list[str]]:
        log = self.directory / "calls.jsonl"
        if not log.is_file():
            return []
        return [json.loads(line) for line in log.read_text("utf-8").splitlines()]

    def asked_for(self, path: str) -> bool:
        return any(path in call for call in self.calls)


@pytest.fixture
def gh_stub(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> GhStub:
    stub = GhStub(tmp_path / "gh-bin")
    monkeypatch.setenv("PATH", str(stub.directory) + os.pathsep + os.environ["PATH"])
    return stub


@pytest.fixture
def stub_issue(gh_stub: GhStub):
    """Register a whole issue (no parent, no relations, no comments) and let a test change any part."""

    def register(
        owner: str = "acme",
        repository: str = "billing-app",
        number: int = 1234,
        **parts,
    ) -> str:
        base = f"repos/{owner}/{repository}/issues/{number}"
        issue = {
            "number": number,
            "title": "Cache the ledger lookup",
            "state": "open",
            "body": "Lookups are slow.",
            "html_url": f"https://github.com/{owner}/{repository}/issues/{number}",
            "labels": [{"name": "enhancement"}],
            **parts.pop("issue", {}),
        }
        gh_stub.respond(base, issue)
        gh_stub.respond(f"{base}/comments", parts.pop("comments", []))
        gh_stub.respond(f"{base}/sub_issues", parts.pop("sub_issues", []))
        gh_stub.respond(f"{base}/dependencies/blocked_by", parts.pop("blocked_by", []))
        gh_stub.respond(f"{base}/dependencies/blocking", parts.pop("blocking", []))
        gh_stub.respond(
            "graphql ClosingPulls",
            {
                "data": {
                    "repository": {
                        "issue": {
                            "closedByPullRequestsReferences": {
                                "nodes": [
                                    {"url": url} for url in parts.pop("closed_by", [])
                                ]
                            }
                        }
                    }
                }
            },
        )
        if "parent" in parts:
            gh_stub.respond(f"{base}/parent", parts.pop("parent"))
        else:
            gh_stub.fail(f"{base}/parent", "gh: No parent issue found (HTTP 404)")
        return base

    return register


AZ_STUB = textwrap.dedent(
    """
    import base64, json, re, sys, time
    from pathlib import Path

    here = Path(__file__).parent
    args = sys.argv[1:]
    with (here / "calls.jsonl").open("a", encoding="utf-8") as log:
        log.write(json.dumps(args) + chr(10))

    routes = json.loads((here / "routes.json").read_text(encoding="utf-8"))

    def values(flag):
        if flag not in args:
            return []
        found = []
        for argument in args[args.index(flag) + 1 :]:
            if argument.startswith("--"):
                break
            found.append(argument)
        return found

    if args[:2] == ["account", "get-access-token"]:
        sys.stdout.write("stub-token" + chr(10))
        sys.exit(0)
    if args[:1] != ["rest"]:
        sys.stderr.write("stub does not handle: " + " ".join(args))
        sys.exit(1)

    body = values("--body")
    if body and body[0].startswith("@"):
        sent = json.loads(Path(body[0][1:]).read_text(encoding="utf-8"))
        with (here / "inputs.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps({"args": args, "input": sent}) + chr(10))

    url = values("--url")[0]
    params = sorted(p for p in values("--url-parameters") if not p.startswith("api-version="))
    key = url + ("?" + "&".join(params) if params else "")
    method = values("--method")[0].upper()
    if method + " " + key in routes:
        key = method + " " + key
    route = routes.get(key, {"stderr": "stub has no route for " + key, "code": 1})

    if isinstance(route, list):
        turn = route.pop(0) if len(route) > 1 else route[0]
        (here / "routes.json").write_text(json.dumps(routes), encoding="utf-8")
        route = turn

    if "thread_into" in route:
        threads = routes[route["thread_into"]]["json"]["value"]
        written = {
            "status": "active",
            "threadContext": None,
            **sent,
            "id": 500 + len(threads),
            "isDeleted": False,
            "comments": [
                {"id": 1, "content": c["content"], "commentType": "text", "author": {"displayName": "Robin"}}
                for c in sent["comments"]
            ],
        }
        threads.append(written)
        route["json"] = written
        (here / "routes.json").write_text(json.dumps(routes), encoding="utf-8")

    time.sleep(route.get("sleep", 0))
    if "stderr" in route:
        sys.stderr.write(route["stderr"])
    output = Path(values("--output-file")[0])
    if "json" in route:
        output.write_text(json.dumps(route["json"]), encoding="utf-8")
    if "b64" in route:
        output.write_bytes(base64.b64decode(route["b64"]))
    if "into" in route:
        written = {"id": route["json"]["id"], "text": sent["text"], "createdBy": {"displayName": "Pablo"}}
        routes[route["into"]]["json"]["comments"].append(written)
        (here / "routes.json").write_text(json.dumps(routes), encoding="utf-8")
    sys.exit(route.get("code", 0))
    """
)


CURL_STUB = textwrap.dedent(
    """
    import base64, json, sys
    from pathlib import Path
    from urllib.parse import quote

    here = Path(__file__).parent
    args = sys.argv[1:]
    routes = json.loads((here / "routes.json").read_text(encoding="utf-8"))

    url, query, headers, data = "", [], [], b""
    position = 0
    while position < len(args):
        argument = args[position]
        if argument in ("-H", "--header", "--url-query", "--data-binary", "-X", "--request"):
            value = args[position + 1]
            position += 2
            if argument in ("-H", "--header"):
                headers += sys.stdin.read().splitlines() if value == "@-" else [value]
            elif argument == "--url-query":
                name, _, content = value.partition("=")
                query.append(name + "=" + quote(content, safe=""))
            elif argument == "--data-binary":
                data = Path(value[1:]).read_bytes()
            continue
        if not argument.startswith("-"):
            url = argument
        position += 1

    with (here / "uploads.jsonl").open("a", encoding="utf-8") as log:
        entry = {"url": url, "query": query, "headers": headers, "b64": base64.b64encode(data).decode()}
        log.write(json.dumps(entry) + chr(10))

    params = sorted(p for p in query if not p.startswith("api-version="))
    key = url + ("?" + "&".join(params) if params else "")
    route = routes.get(key, {"stderr": "stub has no route for " + key, "code": 22})
    if "stderr" in route:
        sys.stderr.write(route["stderr"])
    if "json" in route:
        sys.stdout.write(json.dumps(route["json"]))
    sys.exit(route.get("code", 0))
    """
)


def install_launcher(directory: Path, name: str, script: str) -> None:
    (directory / f"{name}_stub.py").write_text(script, encoding="utf-8")
    python = f'"{sys.executable}" "{directory / f"{name}_stub.py"}"'
    if sys.platform == "win32":
        (directory / f"{name}.cmd").write_bytes(f"@echo off\r\n{python} %*\r\n".encode())
    else:
        launcher = directory / name
        launcher.write_text(f'#!/bin/sh\nexec {python} "$@"\n', encoding="utf-8")
        launcher.chmod(0o755)


class AzStub:
    """
    A fake `az` on PATH that answers `az rest` from registered routes and logs every call.

    A route is the URL plus its sorted `--url-parameters` (without `api-version`),
    written `url?a=1&b=2`; the answer is written to `--output-file`, as `az` does.
    A call takes the route `{METHOD} {url}` when one is registered.
    The JSON a call sends with `--body @file` is logged for `inputs`. A fake
    `curl` beside it answers uploads from the same routes and logs them for `uploads`.
    """

    def __init__(self, directory: Path):
        self.directory = directory
        self.routes: dict = {}
        directory.mkdir()
        (directory / "stub.py").write_text(AZ_STUB, encoding="utf-8")
        python = f'"{sys.executable}" "{directory / "stub.py"}"'
        if sys.platform == "win32":
            script = f"@echo off\r\n{python} %*\r\n"
            (directory / "az.cmd").write_bytes(script.encode("utf-8"))
        else:
            launcher = directory / "az"
            launcher.write_text(f'#!/bin/sh\nexec {python} "$@"\n', encoding="utf-8")
            launcher.chmod(0o755)
        install_launcher(directory, "curl", CURL_STUB)
        self.save()

    def save(self) -> None:
        (self.directory / "routes.json").write_text(
            json.dumps(self.routes), encoding="utf-8"
        )

    def respond(self, route: str, payload: object) -> None:
        self.routes[route] = {"json": payload}
        self.save()

    def respond_commenting(self, route: str, listing: str, payload: dict) -> None:
        """Answer a post of a comment with `payload`, and from then on list the comment sent under `listing`."""
        self.routes[route] = {"json": payload, "into": listing}
        self.save()

    def respond_threading(self, route: str, listing: str, *failures: int) -> None:
        """
        Answer each post of a pull request thread with the thread it makes, listed from then on under `listing`.

        The posts at the positions in `failures`, counted from 0, are refused instead.
        """
        lands = {"thread_into": listing}
        refused = {"stderr": "Bad Request (TF400898)", "code": 1}
        last = max(failures, default=-1)
        self.routes[route] = [
            refused if position in failures else lands for position in range(last + 1)
        ] + [lands]
        self.save()

    def respond_bytes(self, route: str, content: bytes) -> None:
        self.routes[route] = {"b64": base64.b64encode(content).decode()}
        self.save()

    def fail(self, route: str, message: str, code: int = 1) -> None:
        self.routes[route] = {"stderr": message, "code": code}
        self.save()

    def hang(self, route: str, seconds: float) -> None:
        self.routes[route] = {"sleep": seconds}
        self.save()

    @property
    def calls(self) -> list[list[str]]:
        log = self.directory / "calls.jsonl"
        if not log.is_file():
            return []
        return [json.loads(line) for line in log.read_text("utf-8").splitlines()]

    def asked_for(self, fragment: str) -> bool:
        return any(fragment in " ".join(call) for call in self.calls)

    @property
    def inputs(self) -> list[dict]:
        """Each `--body @file` a call sent, with the call's arguments, in order."""
        log = self.directory / "inputs.jsonl"
        if not log.is_file():
            return []
        return [json.loads(line) for line in log.read_text("utf-8").splitlines()]

    @property
    def uploads(self) -> list[dict]:
        """Each file `curl` uploaded: its URL, query, headers and bytes."""
        log = self.directory / "uploads.jsonl"
        if not log.is_file():
            return []
        return [
            {**entry, "bytes": base64.b64decode(entry.pop("b64"))}
            for entry in map(json.loads, log.read_text("utf-8").splitlines())
        ]


@pytest.fixture
def az_stub(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AzStub:
    stub = AzStub(tmp_path / "az-bin")
    monkeypatch.setenv("PATH", str(stub.directory) + os.pathsep + os.environ["PATH"])
    return stub


@pytest.fixture
def stub_work_item(az_stub):
    """Register a whole work item (no relations, no comments); a test changes any part."""

    def register(
        organization: str = "acme",
        project: str = "billing-app",
        number: int = 1234,
        **parts,
    ) -> str:
        base = f"https://dev.azure.com/{organization}"
        item = f"{base}/_apis/wit/workItems/{number}"
        fields = {
            "System.WorkItemType": "User Story",
            "System.TeamProject": project,
            "System.Title": "Cache the ledger lookup",
            "System.State": "Active",
            "System.Description": "<div>Lookups are slow.</div>",
            **parts.pop("fields", {}),
        }
        az_stub.respond(
            f"{item}?fields=System.TeamProject",
            {"id": number, "fields": {"System.TeamProject": project}},
        )
        work_item = {"id": number, "rev": parts.pop("rev", 7), "fields": fields}
        if "relations" in parts:
            work_item["relations"] = parts.pop("relations")
        az_stub.respond(f"{item}?$expand=all", work_item)
        related = parts.pop("related", {})
        if related:
            ids = ",".join(str(related_id) for related_id in sorted(related))
            az_stub.respond(
                f"{base}/_apis/wit/workitems?errorPolicy=Omit"
                f"&fields=System.Title,System.State,System.WorkItemType&ids={ids}",
                {
                    "count": len(related),
                    "value": [
                        {
                            "id": related_id,
                            "fields": {
                                "System.Title": title,
                                "System.State": state,
                                "System.WorkItemType": kind,
                            },
                        }
                        for related_id, (title, state, kind) in sorted(related.items())
                    ],
                },
            )
        encoded = project.replace(" ", "%20")
        az_stub.respond(
            f"{base}/{encoded}/_apis/wit/workItems/{number}/comments",
            {"comments": parts.pop("comments", [])},
        )
        return base

    return register


def git(cwd: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=True
    )
    return result.stdout.strip()


@dataclass
class Repository:
    path: Path
    remote: Path

    def git(self, *args: str) -> str:
        return git(self.path, *args)

    def commit(self, name: str, text: str = "x") -> None:
        (self.path / name).write_text(text, encoding="utf-8")
        self.git("add", name)
        self.git("commit", "-m", f"add {name}")


@pytest.fixture
def make_repository(tmp_path: Path) -> Callable[..., Repository]:
    """A repository on `main` whose `origin` is a local bare repository, with `origin/HEAD` set."""

    def make(name: str = "repo") -> Repository:
        remote = tmp_path / f"{name}.git"
        path = tmp_path / name
        path.mkdir()
        git(tmp_path, "init", "--bare", "--initial-branch=main", str(remote))
        git(path, "init", "--initial-branch=main")
        git(path, "config", "user.email", "test@example.com")
        git(path, "config", "user.name", "Test")
        git(path, "config", "commit.gpgsign", "false")
        git(path, "remote", "add", "origin", str(remote))
        repository = Repository(path, remote)
        repository.commit("README.md")
        git(path, "push", "-u", "origin", "main")
        git(path, "remote", "set-head", "origin", "main")
        return repository

    return make


@pytest.fixture
def repository(make_repository: Callable[..., Repository]) -> Repository:
    return make_repository()


TEMPLATES = Path(__file__).resolve().parents[1] / "shared" / "script" / "templates"
SCRIPT_FIXTURES = Path(__file__).resolve().parent / "fixtures" / "scripts"
# Settings the templates and fixtures read; a developer's shell must not leak into a test.
SCRIPT_VARIABLES = ("EXAMPLE_", "FIXTURE_", "PRODUCTION", "NO_COLOR")
BROWSER_STUB = textwrap.dedent(
    """
    import sys
    from pathlib import Path

    with Path(__file__).with_name("opened.txt").open("a", encoding="utf-8") as log:
        log.write(sys.argv[1] + chr(10))
    """
)


def lines(text: str) -> list[str]:
    return text.strip().splitlines()


@dataclass
class ScriptTool:
    """A script folder in a temporary directory: the templates, the script fixtures and its profiles."""

    dir: Path
    browser: Path

    @property
    def opened_urls(self) -> list[str]:
        """What the scripts asked the browser to open, oldest first."""
        log = self.browser / "opened.txt"
        return log.read_text(encoding="utf-8").splitlines() if log.exists() else []

    def _browser_env(self) -> dict[str, str]:
        # `webbrowser` splits BROWSER like a POSIX shell, which would eat backslashes.
        stub = self.browser / "wslview_stub.py"
        env = {"BROWSER": f'"{Path(sys.executable).as_posix()}" "{stub.as_posix()}" %s'}
        if sys.platform != "win32":
            # Under WSL the templates try `wslview` first, whatever BROWSER says.
            # On Windows a `.cmd` launcher found there would fail to start, bypassing the stub.
            env["PATH"] = str(self.browser) + os.pathsep + os.environ["PATH"]
        return env

    def profile(
        self,
        spec: str,
        dotenv: dict[str, str] | None = None,
        profile_json: dict | None = None,
    ) -> Path:
        directory = self.dir / "profiles" / spec
        directory.mkdir(parents=True, exist_ok=True)
        if dotenv is not None:
            lines = [f"{key}={value}" for key, value in dotenv.items()]
            (directory / ".env").write_text("\n".join(lines) + "\n", encoding="utf-8")
        if profile_json is not None:
            (directory / "profile.json").write_text(json.dumps(profile_json), encoding="utf-8")
        return directory

    def run(
        self,
        command: str,
        *argv: str,
        env: dict[str, str] | None = None,
        stdin: str = "",
        timeout: float = 60,
    ) -> Result:
        clean = {key: value for key, value in os.environ.items() if not key.startswith(SCRIPT_VARIABLES)}
        completed = subprocess.run(
            [sys.executable, str(self.dir / command), *argv],
            check=False,
            cwd=self.dir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            input=stdin,
            timeout=timeout,
            env={
                **clean,
                **self._browser_env(),
                "NO_COLOR": "1",
                "PYTHONIOENCODING": "utf-8",
                **(env or {}),
            },
        )
        return Result(completed.returncode, completed.stdout, completed.stderr)


@pytest.fixture
def script_tool(tmp_path: Path) -> ScriptTool:
    """A script folder holding every template and script fixture, run as a teammate runs it."""
    directory = tmp_path / "tool"
    directory.mkdir()
    for source in (TEMPLATES, SCRIPT_FIXTURES):
        if source.is_dir():
            for path in source.glob("*.py"):
                (directory / path.name).write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    browser = tmp_path / "browser"
    browser.mkdir()
    install_launcher(browser, "wslview", BROWSER_STUB)
    return ScriptTool(directory, browser)
