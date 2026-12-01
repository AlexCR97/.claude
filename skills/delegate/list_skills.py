"""List the skills installed for the current session, as JSON on stdout.

Covers enabled plugins, personal skills (`<claude-home>/skills`) and project
skills (`<project>/.claude/skills`). Prints one object per skill:

    {"plugin": "sdlc", "name": "commit", "description": "...",
     "user_only": false, "path": "..."}

`plugin` is empty for a personal or project skill.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

BLOCK_SCALAR_INDICATORS = {">", ">-", ">+", "|", "|-", "|+"}


def parse_front_matter(text: str) -> dict[str, str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}

    fields: dict[str, str] = {}
    key: str | None = None
    parts: list[str] = []

    def flush() -> None:
        if key is not None:
            fields[key] = unquote(" ".join(parts).strip())

    for line in lines[1:]:
        if line.strip() == "---":
            break
        is_continuation = line[:1] in (" ", "\t") or not line.strip()
        if is_continuation and key is not None:
            parts.append(line.strip())
            continue
        if ":" not in line:
            continue
        flush()
        key, _, value = line.partition(":")
        key = key.strip()
        value = value.strip()
        parts = [] if value in BLOCK_SCALAR_INDICATORS else [value]
    flush()
    return fields


def unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] == '"':
        return value[1:-1].replace('\\"', '"')
    if len(value) >= 2 and value[0] == value[-1] == "'":
        return value[1:-1].replace("''", "'")
    return value


def read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def normalize(path: str | Path) -> str:
    return os.path.normcase(os.path.normpath(str(path)))


def find_project_root(start: Path) -> Path:
    for candidate in [start, *start.parents]:
        if (candidate / ".git").exists():
            return candidate
    return start


def merged_enabled_plugins(claude_home: Path, project: Path) -> dict[str, bool]:
    enabled: dict[str, bool] = {}
    for settings in (
        claude_home / "settings.json",
        project / ".claude" / "settings.json",
        project / ".claude" / "settings.local.json",
    ):
        enabled.update(read_json(settings).get("enabledPlugins", {}))
    return enabled


def plugin_install_paths(claude_home: Path, project: Path) -> list[tuple[str, Path]]:
    enabled = merged_enabled_plugins(claude_home, project)
    installed = read_json(claude_home / "plugins" / "installed_plugins.json")
    found: list[tuple[str, Path]] = []

    for key, installs in installed.get("plugins", {}).items():
        if enabled.get(key) is not True:
            continue
        for install in installs:
            applies_here = install.get("scope") == "user" or (
                normalize(install.get("projectPath", "")) == normalize(project)
            )
            if applies_here:
                found.append((key.split("@")[0], Path(install["installPath"])))
                break
    return found


def plugin_skill_files(install_path: Path) -> list[Path]:
    # A manifest that lists skill paths replaces the default `skills/` folder.
    manifest = read_json(install_path / ".claude-plugin" / "plugin.json")
    declared = manifest.get("skills")
    if declared is None:
        return sorted((install_path / "skills").glob("*/SKILL.md"))

    files: list[Path] = []
    for entry in [declared] if isinstance(declared, str) else declared:
        entry_path = install_path / entry
        if (entry_path / "SKILL.md").is_file():
            files.append(entry_path / "SKILL.md")
        else:
            files += sorted(entry_path.glob("*/SKILL.md"))
    return files


def read_skills(skill_files: list[Path], plugin: str) -> list[dict]:
    skills: list[dict] = []
    for skill_file in skill_files:
        if skill_file.parent.name.startswith("."):
            continue
        try:
            front_matter = parse_front_matter(skill_file.read_text(encoding="utf-8"))
        except OSError:
            continue
        skills.append(
            {
                "plugin": plugin,
                "name": front_matter.get("name") or skill_file.parent.name,
                "description": front_matter.get("description", ""),
                "user_only": front_matter.get("disable-model-invocation", "").lower() == "true",
                "path": str(skill_file),
            }
        )
    return skills


def list_skills(claude_home: Path, project: Path) -> list[dict]:
    skills: list[dict] = []
    for plugin, install_path in plugin_install_paths(claude_home, project):
        skills += read_skills(plugin_skill_files(install_path), plugin)

    personal = claude_home / "skills"
    project_skills = project / ".claude" / "skills"
    skills += read_skills(sorted(personal.glob("*/SKILL.md")), "")
    if normalize(project_skills) != normalize(personal):
        skills += read_skills(sorted(project_skills.glob("*/SKILL.md")), "")
    return skills


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--claude-home", type=Path, default=Path.home() / ".claude")
    parser.add_argument(
        "--project",
        type=Path,
        default=None,
        help="project root; defaults to the nearest git root above the working directory",
    )
    args = parser.parse_args()

    project = args.project or find_project_root(Path.cwd())
    json.dump(list_skills(args.claude_home, project), sys.stdout, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
