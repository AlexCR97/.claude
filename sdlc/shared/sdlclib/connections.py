"""
Connections: a descriptor and optional secrets, side by side in the connections home.

`<profile>.md` is the descriptor and defines the connection. It holds what the
model may read: TOML front matter (`kind`, `production`, `env_file`, `spec` and a
`[public]` table of non-secret values) and then the instructions as markdown.
`<profile>.env` holds the credentials, flat `KEY=VALUE` lines, and only `run`
ever reads it. Nothing here prints a secret: reports carry key names, and the
public values, which are not secret by definition.

The model edits the descriptor with its file tools, so `check` is what keeps it
safe: the line cap, a public key that looks like a secret, a key in both layers.
"""

import os
import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from . import config as configuration
from . import effect, layout, paths, process
from .errors import SdlcError

FENCE = "+++"
MAX_LINES = 50

# A shorter value would mangle ordinary output wherever it happens to appear,
# so it is never masked and `check` warns about it instead.
MASK_MIN_LENGTH = 4

REFERENCE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")

DESCRIPTOR_KEYS = frozenset({"kind", "production", "env_file", "spec", "public"})

# The keys a secrets file held before the descriptor existed, and what replaces each.
LEGACY_KEYS = {
    "CONNECTION_KIND": "kind",
    "CONNECTION_PRODUCTION": "production",
    "CONNECTION_ENV_FILE": "env_file",
}

# A public value is shown and never masked, so a name that says credential is refused.
SECRET_WORDS = frozenset({"SECRET", "PASSWORD", "TOKEN", "KEY"})
ENDPOINT_NAMES = frozenset({"TOKEN_URL"})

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
NAME_SEPARATORS = re.compile(r"[-_.]")
NAME_WORDS = re.compile(r"[^A-Za-z0-9]+")


@dataclass
class ParsedEnv:
    values: dict[str, str] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)


def parse_env(text: str) -> ParsedEnv:
    parsed = ParsedEnv()
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        line = line.removeprefix("export ").lstrip()
        key, separator, value = line.partition("=")
        key = key.strip()
        if not separator or not key:
            parsed.problems.append(f"line {number} is not a KEY=VALUE assignment")
            continue
        parsed.values[key] = expand(key, unquote(value.strip()), parsed)
    return parsed


def unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def expand(key: str, value: str, parsed: ParsedEnv) -> str:
    """A reference takes an earlier key of the same file first, then the process environment."""

    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name in parsed.values:
            return parsed.values[name]
        if name in os.environ:
            return os.environ[name]
        parsed.problems.append(f"{key} references ${{{name}}}, which is not defined")
        return match.group(0)

    return REFERENCE.sub(replace, value)


@dataclass
class Descriptor:
    kind: str | None = None
    production: bool | None = None
    env_file: str | None = None
    spec: str | None = None
    public: dict[str, str] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def read_descriptor(file: Path) -> Descriptor:
    """The front matter of `<profile>.md`, with every problem found and none raised."""
    descriptor = Descriptor()
    lines = file.read_text(encoding="utf-8-sig").splitlines()
    if len(lines) > MAX_LINES:
        descriptor.problems.append(
            f"{file.name} has {len(lines)} lines, over the {MAX_LINES}-line cap"
        )
    if not lines or lines[0].strip() != FENCE:
        descriptor.problems.append(
            f"{file.name} does not start with a {FENCE} line opening its TOML front matter"
        )
        return descriptor
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == FENCE), None)
    if end is None:
        descriptor.problems.append(
            f"the front matter of {file.name} is never closed with a {FENCE} line"
        )
        return descriptor
    try:
        data = tomllib.loads("\n".join(lines[1:end]))
    except tomllib.TOMLDecodeError as error:
        descriptor.problems.append(
            f"the front matter of {file.name} is not valid TOML ({error})"
        )
        return descriptor
    check_descriptor(data, descriptor, file)
    return descriptor


def check_descriptor(data: dict, descriptor: Descriptor, file: Path) -> None:
    problems = descriptor.problems
    for key in data:
        if key not in DESCRIPTOR_KEYS:
            allowed = ", ".join(sorted(DESCRIPTOR_KEYS))
            problems.append(f"'{key}' is not a front matter key ({allowed})")

    kind = data.get("kind")
    if "kind" not in data:
        problems.append(f"kind is missing from the front matter of {file.name}")
    elif not isinstance(kind, str) or not kind.strip():
        problems.append("kind must be a non-empty string")
    else:
        descriptor.kind = kind

    if "production" in data:
        if isinstance(data["production"], bool):
            descriptor.production = data["production"]
        else:
            # Unreadable means production: a wrong guess of production costs a question.
            descriptor.production = True
            problems.append("production must be true or false")

    for key in ("env_file", "spec"):
        if key in data and (not isinstance(data[key], str) or not data[key].strip()):
            problems.append(f"{key} must be a non-empty string")
    if isinstance(data.get("env_file"), str):
        descriptor.env_file = data["env_file"]
    if isinstance(data.get("spec"), str) and data["spec"].strip():
        descriptor.spec = data["spec"]
        check_spec(descriptor)

    public = data.get("public", {})
    if not isinstance(public, dict):
        problems.append('public must be a table of NAME = "value" lines')
        return
    for name, value in public.items():
        if not isinstance(value, str):
            problems.append(f"public.{name} must be a string")
            continue
        descriptor.public[name] = value
        if looks_like_a_secret(name):
            problems.append(
                f"public.{name} looks like a credential, and a public value is shown "
                "and never masked: move it to the secrets file"
            )


def looks_like_a_secret(name: str) -> bool:
    if name.upper() in ENDPOINT_NAMES:
        return False
    return any(word in SECRET_WORDS for word in NAME_WORDS.split(name.upper()))


def shown(public: Mapping[str, str]) -> dict[str, str]:
    """The public values a report may print: never one whose name says it is a credential."""
    return {
        name: value for name, value in public.items() if not looks_like_a_secret(name)
    }


def check_spec(descriptor: Descriptor) -> None:
    spec = descriptor.spec or ""
    if spec.startswith("https://"):
        return
    if spec.startswith("~") or Path(spec).is_absolute():
        if not Path(spec).expanduser().exists():
            descriptor.warnings.append(f"spec {spec} does not exist on this machine")
        return
    descriptor.problems.append(
        "spec must be an https:// URL or an absolute or ~ path to a file"
    )


@dataclass
class Connection:
    profile: str
    descriptor: Descriptor | None = None
    secrets: dict[str, str] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def load_connection(profile: str) -> Connection:
    """The descriptor, the secrets and every problem across them. Reads the secrets file."""
    home = paths.connections_home()
    descriptor_file = home / f"{profile}.md"
    secrets_file = home / f"{profile}.env"
    connection = Connection(profile)
    problems = connection.problems

    if not layout.is_profile_name(profile):
        problems.append(
            f"'{profile}' is not a valid profile name "
            "(lowercase letters, digits, '.', '_' and '-')"
        )
    if descriptor_file.is_file():
        connection.descriptor = read_descriptor(descriptor_file)
        problems.extend(connection.descriptor.problems)
        connection.warnings.extend(connection.descriptor.warnings)
    else:
        problems.append(
            f"{profile}.md is missing: a connection is defined by a {profile}.md "
            f'whose front matter holds `kind = "..."`'
        )

    if secrets_file.is_file():
        parsed = parse_env(secrets_file.read_text(encoding="utf-8"))
        problems.extend(parsed.problems)
        for key, replacement in LEGACY_KEYS.items():
            if key in parsed.values:
                del parsed.values[key]
                problems.append(
                    f"{key} is a legacy key: remove it from {profile}.env and set "
                    f"`{replacement}` in the front matter of {profile}.md"
                )
        connection.secrets.update(parsed.values)

    descriptor = connection.descriptor
    if descriptor and descriptor.env_file:
        target = home / Path(descriptor.env_file).expanduser()
        if not target.is_file():
            problems.append(
                f"env_file names {descriptor.env_file}, which is not a file"
            )
        else:
            referenced = parse_env(target.read_text(encoding="utf-8"))
            problems.extend(
                f"{target.name}: {problem}" for problem in referenced.problems
            )
            for key, value in referenced.values.items():
                connection.secrets.setdefault(key, value)

    if descriptor:
        for key in connection.secrets:
            if key in descriptor.public:
                problems.append(f"{key} is in both the [public] table and the secrets")
    connection.warnings.extend(
        f"{key} is shorter than {MASK_MIN_LENGTH} characters, so it will not be masked"
        for key, value in connection.secrets.items()
        if 0 < len(value) < MASK_MIN_LENGTH
    )
    return connection


def descriptor_stems() -> list[str]:
    home = paths.connections_home()
    return sorted(file.stem for file in home.glob("*.md")) if home.is_dir() else []


def connection_stems() -> list[str]:
    """Every name that has a descriptor or a secrets file, so an orphan `.env` is reported."""
    home = paths.connections_home()
    if not home.is_dir():
        return []
    return sorted(
        {file.stem for file in home.glob("*.md")}
        | {file.stem for file in home.glob("*.env")}
    )


def classify_by_name(profile: str) -> bool | None:
    """
    Whether a profile name says production: True, False, or None when it says nothing.

    A production segment wins even beside a non-production one (`dev-prod-mirror`),
    except `pre` directly followed by `prod`, which is the one term `pre-prod`.
    """
    segments = [part for part in NAME_SEPARATORS.split(profile.casefold()) if part]
    production = False
    recognised = False
    index = 0
    while index < len(segments):
        segment = segments[index]
        if segment == "pre" and segments[index + 1 : index + 2] == ["prod"]:
            recognised = True
            index += 2
            continue
        if segment in PRODUCTION_SEGMENTS:
            production = True
        elif segment in NON_PRODUCTION_SEGMENTS:
            recognised = True
        index += 1
    if production:
        return True
    return False if recognised else None


def production_mark(
    profile: str,
    flag: bool | None,
    entry: Mapping[str, object] | None = None,
    environments: list[dict] | None = None,
) -> tuple[bool, str]:
    """
    The mark and what decided it, strongest first: the linked environment's, then
    the registry entry's and the descriptor's own marks (either saying production
    wins), then the name. Anything unrecognised is production.
    """
    entry = entry or {}
    linked = entry.get("environment")
    if linked is not None:
        for environment in environments or []:
            if environment["name"].casefold() == str(linked).casefold():
                return environment["production"], "environment"
    marks: list[tuple[bool, str]] = []
    if "production" in entry:
        marks.append((bool(entry["production"]), "registry"))
    if flag is not None:
        marks.append((flag, "descriptor"))
    if marks:
        decided = any(mark for mark, _ in marks)
        return decided, next(source for mark, source in marks if mark == decided)
    by_name = classify_by_name(profile)
    if by_name is not None:
        return by_name, "name"
    return True, "default"


def registered_connections(
    context_text: str | None,
) -> tuple[dict[str, dict], list[dict]]:
    """The context's registry by profile name, and the environments its product lists."""
    context = layout.parse_context(context_text)
    if context is None:
        return {}, []
    effective = configuration.load().effective(context.namespace, context.product)
    registry = {entry["profile"]: entry for entry in effective.get("connections", [])}
    return registry, effective.get("environments", [])


def sensitive_patterns(context_text: str | None) -> list[str]:
    """The `sensitive` targets effective for the context, as `effect` reads them."""
    context = layout.parse_context(context_text)
    config = configuration.load()
    effective = config.effective(
        context.namespace if context else config.default_namespace(),
        context.product if context else None,
    )
    return effective.get("sensitive", [])


def list_connections(context_text: str | None) -> Mapping[str, object]:
    """Every connection with what the model may read of it. Never opens a secrets file."""
    registry, environments = registered_connections(context_text)
    home = paths.connections_home()
    stems = [stem for stem in descriptor_stems() if layout.is_profile_name(stem)]
    entries = []
    for profile in sorted({*stems, *registry}):
        has_file = profile in stems
        descriptor = read_descriptor(home / f"{profile}.md") if has_file else None
        entry = registry.get(profile)
        production, source = production_mark(
            profile, descriptor.production if descriptor else None, entry, environments
        )
        entries.append(
            {
                "profile": profile,
                "kind": descriptor.kind if descriptor else None,
                "production": production,
                "production_source": source,
                "environment": entry.get("environment") if entry else None,
                "registered": entry is not None,
                "file": has_file,
                "spec": descriptor.spec if descriptor else None,
                "public": shown(descriptor.public) if descriptor else {},
            }
        )
    return {"home": str(home), "connections": entries}


def check_connections() -> dict[str, object]:
    reports = []
    for profile in connection_stems():
        connection = load_connection(profile)
        reports.append(
            {
                "profile": profile,
                "ok": not connection.problems,
                "problems": connection.problems,
                "warnings": connection.warnings,
                "keys": list(connection.secrets),
                "public": shown(connection.descriptor.public)
                if connection.descriptor
                else {},
            }
        )
    return {"ok": all(report["ok"] for report in reports), "profiles": reports}


def mask(text: str, secrets: list[str]) -> str:
    """Longest first, so a value holding a shorter one is masked whole."""
    for secret in sorted(secrets, key=len, reverse=True):
        text = text.replace(secret, "***")
    return text


def run_command(
    profile: str,
    command: list[str],
    context_text: str | None = None,
    approved: bool = False,
    dry_run: bool = False,
) -> dict[str, object]:
    home = paths.connections_home()
    if not layout.is_profile_name(profile):
        raise SdlcError(f"'{profile}' is not a valid profile name")
    if (
        not (home / f"{profile}.md").is_file()
        and not (home / f"{profile}.env").is_file()
    ):
        raise SdlcError(f"no connection '{profile}' in {home}")
    if not command:
        raise SdlcError("connection run takes a command after `--`")
    connection = load_connection(profile)
    descriptor = connection.descriptor
    if connection.problems or descriptor is None:
        raise SdlcError(
            f"connection '{profile}' has problems",
            hint="Run `connection check` to see them.",
        )
    registry, environments = registered_connections(context_text)
    production, source = production_mark(
        profile, descriptor.production, registry.get(profile), environments
    )
    reasons = []
    if production:
        reasons.append(
            f"'{profile}' is a production connection (decided by its {source})"
        )
    hits = effect.sensitive_hits(
        " ".join([profile, *command]), sensitive_patterns(context_text)
    )
    if hits:
        reasons.append("it targets a sensitive pattern: " + ", ".join(hits))
    refusal = (
        "; ".join(reasons) + ". Approve only once the user has said yes to this run, "
        "and a production connection only when their message names it"
        if reasons and not approved
        else None
    )
    injected = {**descriptor.public, **connection.secrets}
    secrets = [
        value for value in connection.secrets.values() if len(value) >= MASK_MIN_LENGTH
    ]
    if dry_run:
        return {
            "profile": profile,
            "production": production,
            "production_source": source,
            "dry_run": True,
            "would_refuse": refusal is not None,
            "reason": refusal,
            "variables": list(injected),
            "command": [mask(part, secrets) for part in command],
        }
    if refusal:
        return {
            "profile": profile,
            "production": production,
            "production_source": source,
            "refused": True,
            "reason": refusal,
        }
    completed = process.run(command, text=True, env={**os.environ, **injected})
    return {
        "profile": profile,
        "production": production,
        "production_source": source,
        "exit_code": completed.returncode,
        "stdout": mask(completed.stdout, secrets),
        "stderr": mask(completed.stderr, secrets),
    }
