"""
Connections: one directory per connection profile in the connections home.

`connection.json` is the descriptor and defines the connection: the
`surface` it reaches, `production`, `env_file`, `keywords` and a `public`
object of non-secret values. The surface holds the `kind` and the `specs`.
`instructions.md`, optional, is prose the model reads to use the system in
this connection's environment. `.env`, optional, holds the credentials as flat `KEY=VALUE` lines,
and only `run` ever reads it. Any other file in the directory is the
developer's, such as a downloaded spec. Nothing here prints a secret: reports
carry key names, and the public values, which are not secret by definition.

The model edits the descriptor and the instructions with its file tools, so
`check` is what keeps them safe: the line cap, a public key that looks like a
secret, a key in both layers.
"""

import json
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from . import config as configuration
from . import effect, environments, layout, paths, process, surfaces
from .errors import SdlcError

DESCRIPTOR_FILE = "connection.json"
INSTRUCTIONS_FILE = "instructions.md"
SECRETS_FILE = ".env"
MAX_INSTRUCTION_LINES = 200

# A shorter value would mangle ordinary output wherever it happens to appear,
# so it is never masked and `check` warns about it instead.
MASK_MIN_LENGTH = 4

REFERENCE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")

DESCRIPTOR_KEYS = frozenset({"surface", "production", "env_file", "keywords", "public"})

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
    surface: str | None = None
    production: bool | None = None
    env_file: str | None = None
    keywords: list[str] = field(default_factory=list)
    public: dict[str, str] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def read_descriptor(directory: Path) -> Descriptor:
    """The `connection.json` of a connection directory, with every problem found and none raised."""
    descriptor = Descriptor()
    name = f"{directory.name}/{DESCRIPTOR_FILE}"
    try:
        data = json.loads((directory / DESCRIPTOR_FILE).read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as error:
        descriptor.problems.append(f"{name} is not valid JSON ({error})")
        return descriptor
    if not isinstance(data, dict):
        descriptor.problems.append(f"{name} must hold a JSON object")
        return descriptor
    check_descriptor(data, descriptor, directory)
    return descriptor


def check_descriptor(data: dict, descriptor: Descriptor, directory: Path) -> None:
    problems = descriptor.problems
    for key in data:
        if key not in DESCRIPTOR_KEYS:
            allowed = ", ".join(sorted(DESCRIPTOR_KEYS))
            problems.append(f"'{key}' is not a {DESCRIPTOR_FILE} key ({allowed})")

    surface = data.get("surface")
    if "surface" not in data:
        problems.append(
            f"surface is missing from {directory.name}/{DESCRIPTOR_FILE}: "
            "name the surface it reaches"
        )
    elif not isinstance(surface, str) or not layout.is_profile_name(surface):
        problems.append("surface must be a surface name")
    else:
        descriptor.surface = surface

    if "production" in data:
        if isinstance(data["production"], bool):
            descriptor.production = data["production"]
        else:
            # Unreadable means production: a wrong guess of production costs a question.
            descriptor.production = True
            problems.append("production must be true or false")

    env_file = data.get("env_file")
    if "env_file" in data and (not isinstance(env_file, str) or not env_file.strip()):
        problems.append("env_file must be a non-empty string")
    elif isinstance(env_file, str):
        descriptor.env_file = env_file

    descriptor.keywords = string_list(data, "keywords", problems)

    public = data.get("public", {})
    if not isinstance(public, dict):
        problems.append('public must be an object of "NAME": "value" pairs')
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


def string_list(data: dict, key: str, problems: list[str]) -> list[str]:
    value = data.get(key, [])
    if not isinstance(value, list) or not all(
        isinstance(item, str) and item.strip() for item in value
    ):
        problems.append(f"{key} must be a list of non-empty strings")
        return []
    return value


@dataclass
class Connection:
    profile: str
    descriptor: Descriptor | None = None
    secrets: dict[str, str] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def load_connection(profile: str) -> Connection:
    """The descriptor, the secrets and every problem across them. Reads the secrets file."""
    directory = paths.connections_home() / profile
    connection = Connection(profile)
    problems = connection.problems

    if not layout.is_profile_name(profile):
        problems.append(
            f"'{profile}' is not a valid profile name "
            "(lowercase letters, digits, '.', '_' and '-')"
        )
    if (directory / DESCRIPTOR_FILE).is_file():
        connection.descriptor = read_descriptor(directory)
        problems.extend(connection.descriptor.problems)
        connection.warnings.extend(connection.descriptor.warnings)
    else:
        problems.append(
            f"{profile}/{DESCRIPTOR_FILE} is missing: a connection is defined by a "
            f'{DESCRIPTOR_FILE} that names its "surface"'
        )
    descriptor = connection.descriptor
    if descriptor and descriptor.surface and not surface_exists(descriptor.surface):
        problems.append(f"surface '{descriptor.surface}' does not exist")

    instructions = directory / INSTRUCTIONS_FILE
    if instructions.is_file():
        count = len(instructions.read_text(encoding="utf-8-sig").splitlines())
        if count > MAX_INSTRUCTION_LINES:
            problems.append(
                f"{profile}/{INSTRUCTIONS_FILE} has {count} lines, "
                f"over the {MAX_INSTRUCTION_LINES}-line cap"
            )

    secrets_file = directory / SECRETS_FILE
    if secrets_file.is_file():
        parsed = parse_env(secrets_file.read_text(encoding="utf-8"))
        problems.extend(parsed.problems)
        connection.secrets.update(parsed.values)

    if descriptor and descriptor.env_file:
        target = directory / Path(descriptor.env_file).expanduser()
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
                problems.append(f"{key} is in both the public values and the secrets")
    connection.warnings.extend(
        f"{key} is shorter than {MASK_MIN_LENGTH} characters, so it will not be masked"
        for key, value in connection.secrets.items()
        if 0 < len(value) < MASK_MIN_LENGTH
    )
    return connection


def surface_exists(name: str) -> bool:
    return (paths.surfaces_home() / name / surfaces.DESCRIPTOR_FILE).is_file()


def described_surface(descriptor: Descriptor | None) -> surfaces.Surface | None:
    """The surface a connection names, when it exists: it holds the kind and the specs."""
    if descriptor is None or not descriptor.surface:
        return None
    if not surface_exists(descriptor.surface):
        return None
    return surfaces.load_surface(descriptor.surface)


def matched_keywords(
    descriptor: Descriptor | None,
    surface: surfaces.Surface | None,
    environment: environments.Environment | None,
) -> list[str]:
    """The connection's own, its surface's and its environment's, in that order, each once."""
    layers = [
        descriptor.keywords if descriptor else [],
        surface.keywords if surface else [],
        environment.keywords if environment else [],
    ]
    return list(dict.fromkeys(keyword for layer in layers for keyword in layer))


def connection_directories() -> list[str]:
    """
    Every directory of the connections home, so one without a descriptor or with a
    bad name is reported. Loose files are not connections, and a dot directory
    (`.git`) is the developer's own.
    """
    home = paths.connections_home()
    if not home.is_dir():
        return []
    return sorted(
        entry.name
        for entry in home.iterdir()
        if entry.is_dir() and not entry.name.startswith(".")
    )


def defined_profiles() -> list[str]:
    home = paths.connections_home()
    return [
        name
        for name in connection_directories()
        if layout.is_profile_name(name) and (home / name / DESCRIPTOR_FILE).is_file()
    ]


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
    environment: environments.Environment | None = None,
) -> tuple[bool, str]:
    """
    The mark and what decided it, strongest first: its environment's, then the
    registry entry's and the descriptor's own marks (either saying production
    wins), then the name. Anything unrecognised is production.
    """
    entry = entry or {}
    if environment is not None and environment.production is not None:
        return environment.production, "environment"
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
    owners: Mapping[str, environments.Environment],
) -> dict[str, dict]:
    """
    The context's registry by profile name: its own entries, then every member of
    an environment its product names, which needs no entry of its own.
    """
    context = layout.parse_context(context_text)
    if context is None:
        return {}
    effective = configuration.load().effective(context.namespace, context.product)
    registry = {entry["profile"]: entry for entry in effective.get("connections", [])}
    named = set(effective.get("environments", []))
    for member, environment in owners.items():
        if environment.name in named:
            registry.setdefault(member, {"profile": member})
    return registry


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
    owners = environments.memberships()
    registry = registered_connections(context_text, owners)
    home = paths.connections_home()
    defined = defined_profiles()
    entries = []
    for profile in sorted({*defined, *registry}):
        directory = home / profile
        descriptor = read_descriptor(directory) if profile in defined else None
        entry = registry.get(profile)
        environment = owners.get(profile)
        surface = described_surface(descriptor)
        production, source = production_mark(
            profile, descriptor.production if descriptor else None, entry, environment
        )
        entries.append(
            {
                "profile": profile,
                "surface": descriptor.surface if descriptor else None,
                "kind": surface.kind if surface else None,
                "production": production,
                "production_source": source,
                "environment": environment.name if environment else None,
                "registered": entry is not None,
                "defined": descriptor is not None,
                "directory": str(directory) if descriptor else None,
                "instructions": (directory / INSTRUCTIONS_FILE).is_file(),
                "specs": surface.specs if surface else [],
                "keywords": matched_keywords(descriptor, surface, environment),
                "public": shown(descriptor.public) if descriptor else {},
            }
        )
    return {"home": str(home), "connections": entries}


def check_connections() -> dict[str, object]:
    reports = []
    for profile in connection_directories():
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
    if not (home / profile).is_dir():
        raise SdlcError(f"no connection '{profile}' in {home}")
    if not command:
        raise SdlcError("connection run takes a command after `--`")
    connection = load_connection(profile)
    descriptor = connection.descriptor
    # A connection without its surface has no kind or specs to use it by.
    surface = descriptor.surface if descriptor else None
    if descriptor is not None and surface is None:
        raise SdlcError(
            f"connection '{profile}' has no surface",
            hint="Name the surface it reaches with /sdlc:connect.",
        )
    if surface is not None and not surface_exists(surface):
        raise SdlcError(
            f"connection '{profile}' has no surface '{surface}' to reach",
            hint="Create that surface, or name another, with /sdlc:connect.",
        )
    if connection.problems or descriptor is None:
        raise SdlcError(
            f"connection '{profile}' has problems",
            hint="Run `connection check` to see them.",
        )
    owners = environments.memberships()
    registry = registered_connections(context_text, owners)
    production, source = production_mark(
        profile, descriptor.production, registry.get(profile), owners.get(profile)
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
