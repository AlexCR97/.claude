"""
Environments: one directory per environment in the environments home.

`environment.json` defines it: a boolean `production`, the `connections` that
reach it (profile names) and optional `keywords`. `instructions.md`, optional,
is prose the model reads to act there as a real user or consumer would.
`proofs/` holds the proofs made there without a ticket. A product names the
environments it deploys to in its `environments`, so one environment serves
every product that names it.

`local`, this machine, always exists and is never production; its directory is
optional and adds members and instructions.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from . import config as configuration
from . import layout, paths

DESCRIPTOR_FILE = "environment.json"
INSTRUCTIONS_FILE = "instructions.md"
DESCRIPTOR_KEYS = frozenset({"production", "connections", "keywords"})
LOCAL = "local"


@dataclass
class Environment:
    name: str
    directory: Path
    production: bool | None = None
    connections: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


def environment_directories() -> list[str]:
    """Every directory of the environments home; a dot directory (`.git`) is the developer's own."""
    home = paths.environments_home()
    if not home.is_dir():
        return []
    return sorted(
        entry.name
        for entry in home.iterdir()
        if entry.is_dir() and not entry.name.startswith(".")
    )


def load_environment(name: str) -> Environment:
    """The descriptor's values, keeping only those of the right shape, and every problem."""
    directory = paths.environments_home() / name
    environment = Environment(name, directory)
    problems = environment.problems
    if not layout.is_profile_name(name):
        problems.append(
            f"'{name}' is not a valid environment name "
            "(lowercase letters, digits, '.', '_' and '-')"
        )
    descriptor = directory / DESCRIPTOR_FILE
    if name == LOCAL:
        environment.production = False
    if not descriptor.is_file():
        if name != LOCAL:
            problems.append(f"{name}/{DESCRIPTOR_FILE} is missing")
        return environment
    try:
        data = json.loads(descriptor.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError:
        problems.append(f"{name}/{DESCRIPTOR_FILE} is not valid JSON")
        return environment
    if not isinstance(data, dict):
        problems.append(f"{name}/{DESCRIPTOR_FILE} must hold a JSON object")
        return environment

    for key in data:
        if key not in DESCRIPTOR_KEYS:
            problems.append(
                f"'{key}' is not an environment key ({', '.join(sorted(DESCRIPTOR_KEYS))})"
            )
    # Production gates deploys and proofs, so it is stated, never guessed from the name.
    if name == LOCAL:
        if data.get("production", False) is not False:
            problems.append(
                f"'{LOCAL}' is reserved for this machine and is never production"
            )
    elif isinstance(data.get("production"), bool):
        environment.production = data["production"]
    else:
        problems.append("'production' is required, a boolean")
    members = data.get("connections", [])
    if isinstance(members, list) and all(
        isinstance(member, str) and layout.is_profile_name(member) for member in members
    ):
        environment.connections = members
    else:
        problems.append("'connections' must be a list of profile names")
    keywords = data.get("keywords", [])
    if isinstance(keywords, list) and all(
        isinstance(keyword, str) and keyword.strip() for keyword in keywords
    ):
        environment.keywords = keywords
    else:
        problems.append("'keywords' must be a list of non-empty strings")
    return environment


def memberships() -> dict[str, Environment]:
    """
    Each member profile with its environment. A profile listed by two belongs to
    the first by name; `check` reports the second.
    """
    owners: dict[str, Environment] = {}
    for name in environment_directories():
        environment = load_environment(name)
        for member in environment.connections:
            owners.setdefault(member, environment)
    return owners


def naming_products(config: configuration.Config) -> dict[str, list[str]]:
    """Each environment name with the products that name it, as `namespace/product`."""
    named: dict[str, list[str]] = {}
    for product, level in sorted(
        config.products.items(), key=lambda item: (item[0].namespace, item[0].name)
    ):
        for name in level.get("environments", []):
            named.setdefault(name, []).append(f"{product.namespace}/{product.name}")
    return named


def list_environments() -> Mapping[str, object]:
    products = naming_products(configuration.load())
    entries = []
    for name in sorted({*environment_directories(), LOCAL}):
        if not layout.is_profile_name(name):
            continue
        environment = load_environment(name)
        entries.append(
            {
                "name": name,
                "production": environment.production,
                "connections": environment.connections,
                "keywords": environment.keywords,
                "instructions": (environment.directory / INSTRUCTIONS_FILE).is_file(),
                "directory": str(environment.directory),
                "products": products.get(name, []),
            }
        )
    return {"home": str(paths.environments_home()), "environments": entries}


def check_environments() -> dict[str, object]:
    loaded = [load_environment(name) for name in environment_directories()]
    owners: dict[str, list[str]] = {}
    for environment in loaded:
        for member in environment.connections:
            owners.setdefault(member, []).append(environment.name)
    connections_home = paths.connections_home()
    for environment in loaded:
        for member in environment.connections:
            if not (connections_home / member).is_dir():
                environment.problems.append(
                    f"member '{member}' has no connection directory"
                )
            # A connection reaches one system in one environment, so it has one production mark.
            environment.problems.extend(
                f"member '{member}' also belongs to '{other}'"
                for other in owners[member]
                if other != environment.name
            )
    reports = [
        {
            "name": environment.name,
            "ok": not environment.problems,
            "problems": environment.problems,
        }
        for environment in loaded
    ]
    existing = {environment.name for environment in loaded}
    products = []
    for product, level in sorted(
        configuration.load().products.items(),
        key=lambda item: (item[0].namespace, item[0].name),
    ):
        named = level.get("environments", [])
        if not named:
            continue
        problems = [
            f"names environment '{name}', which does not exist"
            for name in named
            if name not in existing
        ]
        products.append(
            {
                "product": f"{product.namespace}/{product.name}",
                "file": str(paths.product_config_path(product.namespace, product.name)),
                "ok": not problems,
                "problems": problems,
            }
        )
    return {
        "ok": all(report["ok"] for report in [*reports, *products]),
        "environments": reports,
        "products": products,
    }
