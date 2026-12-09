"""
Surfaces: one directory per surface in the surfaces home.

A surface is what a system exposes for use (a web application, a REST API, a
CLI, a database), whatever the environment it runs in. `surface.json` defines
it: its `kind`, the `specs` saying how it works and optional `keywords`.
`instructions.md`, optional, is prose the model reads to use it in any
environment. A connection names the surface it reaches, in one environment, as
one identity.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from . import layout, paths

DESCRIPTOR_FILE = "surface.json"
INSTRUCTIONS_FILE = "instructions.md"
DESCRIPTOR_KEYS = frozenset({"kind", "specs", "keywords"})
MAX_INSTRUCTION_LINES = 200

# Read here rather than through `connections`, which reads surfaces itself.
CONNECTION_DESCRIPTOR_FILE = "connection.json"


@dataclass
class Surface:
    name: str
    directory: Path
    kind: str | None = None
    specs: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def surface_directories() -> list[str]:
    """Every directory of the surfaces home; a dot directory (`.git`) is the developer's own."""
    home = paths.surfaces_home()
    if not home.is_dir():
        return []
    return sorted(
        entry.name
        for entry in home.iterdir()
        if entry.is_dir() and not entry.name.startswith(".")
    )


def load_surface(name: str) -> Surface:
    """The descriptor's values, keeping only those of the right shape, and every problem."""
    directory = paths.surfaces_home() / name
    surface = Surface(name, directory)
    if not layout.is_profile_name(name):
        surface.problems.append(
            f"'{name}' is not a valid surface name "
            "(lowercase letters, digits, '.', '_' and '-')"
        )
    descriptor = directory / DESCRIPTOR_FILE
    if not descriptor.is_file():
        surface.problems.append(f"{name}/{DESCRIPTOR_FILE} is missing")
        return surface
    try:
        data = json.loads(descriptor.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError:
        surface.problems.append(f"{name}/{DESCRIPTOR_FILE} is not valid JSON")
        return surface
    if not isinstance(data, dict):
        surface.problems.append(f"{name}/{DESCRIPTOR_FILE} must hold a JSON object")
        return surface

    problems = surface.problems
    for key in data:
        if key not in DESCRIPTOR_KEYS:
            problems.append(
                f"'{key}' is not a surface key ({', '.join(sorted(DESCRIPTOR_KEYS))})"
            )
    kind = data.get("kind")
    if isinstance(kind, str) and kind.strip():
        surface.kind = kind
    else:
        problems.append("'kind' is required, a non-empty string")
    surface.specs = strings(data, "specs", problems)
    for spec in surface.specs:
        check_spec(spec, surface)
    surface.keywords = strings(data, "keywords", problems)
    return surface


def strings(data: dict, key: str, problems: list[str]) -> list[str]:
    value = data.get(key, [])
    if isinstance(value, list) and all(
        isinstance(item, str) and item.strip() for item in value
    ):
        return value
    problems.append(f"'{key}' must be a list of non-empty strings")
    return []


def check_spec(spec: str, surface: Surface) -> None:
    """An `https://` URL, or a path: absolute, `~`, or relative to the surface directory."""
    if spec.startswith("https://"):
        return
    if "://" in spec:
        surface.problems.append(
            f"spec {spec} must be an https:// URL or a path to a file"
        )
        return
    if not (surface.directory / Path(spec).expanduser()).exists():
        surface.warnings.append(f"spec {spec} does not exist on this machine")


def naming_connections() -> dict[str, list[str]]:
    """Each surface name with the connections whose descriptor names it."""
    home = paths.connections_home()
    named: dict[str, list[str]] = {}
    if not home.is_dir():
        return named
    for entry in sorted(home.iterdir()):
        descriptor = entry / CONNECTION_DESCRIPTOR_FILE
        if entry.name.startswith(".") or not descriptor.is_file():
            continue
        try:
            data = json.loads(descriptor.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError:
            continue
        surface = data.get("surface") if isinstance(data, dict) else None
        if isinstance(surface, str):
            named.setdefault(surface, []).append(entry.name)
    return named


def list_surfaces() -> Mapping[str, object]:
    users = naming_connections()
    entries = []
    for name in surface_directories():
        if not layout.is_profile_name(name):
            continue
        surface = load_surface(name)
        entries.append(
            {
                "name": name,
                "kind": surface.kind,
                "specs": surface.specs,
                "keywords": surface.keywords,
                "instructions": (surface.directory / INSTRUCTIONS_FILE).is_file(),
                "directory": str(surface.directory),
                "connections": users.get(name, []),
            }
        )
    return {"home": str(paths.surfaces_home()), "surfaces": entries}


def check_surfaces() -> dict[str, object]:
    users = naming_connections()
    reports = []
    for name in surface_directories():
        surface = load_surface(name)
        instructions = surface.directory / INSTRUCTIONS_FILE
        if instructions.is_file():
            count = len(instructions.read_text(encoding="utf-8-sig").splitlines())
            if count > MAX_INSTRUCTION_LINES:
                surface.problems.append(
                    f"{name}/{INSTRUCTIONS_FILE} has {count} lines, "
                    f"over the {MAX_INSTRUCTION_LINES}-line cap"
                )
        if name not in users:
            surface.warnings.append("no connection names this surface")
        reports.append(
            {
                "name": name,
                "ok": not surface.problems,
                "problems": surface.problems,
                "warnings": surface.warnings,
            }
        )
    return {"ok": all(report["ok"] for report in reports), "surfaces": reports}
