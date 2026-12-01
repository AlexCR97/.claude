import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "skills" / "delegate" / "list_skills.py"


@pytest.fixture(scope="module")
def scan():
    spec = importlib.util.spec_from_file_location("list_skills", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_skill(directory: Path, name: str, front_matter: str = "") -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: does {name}\n{front_matter}---\nbody\n",
        encoding="utf-8",
    )


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def install_plugin(claude_home: Path, key: str, install: dict, manifest: dict | None = None) -> Path:
    install_path = claude_home / "plugins" / "cache" / key.replace("@", "-")
    if manifest is not None:
        write_json(install_path / ".claude-plugin" / "plugin.json", manifest)
    installed_file = claude_home / "plugins" / "installed_plugins.json"
    installed = json.loads(installed_file.read_text()) if installed_file.exists() else {"plugins": {}}
    installed["plugins"][key] = [{**install, "installPath": str(install_path)}]
    write_json(installed_file, installed)
    return install_path


def enable(path: Path, **plugins: bool) -> None:
    existing = json.loads(path.read_text()) if path.exists() else {}
    existing.setdefault("enabledPlugins", {}).update({k.replace("__", "@"): v for k, v in plugins.items()})
    write_json(path, existing)


def names(skills: list[dict]) -> set[tuple[str, str]]:
    return {(s["plugin"], s["name"]) for s in skills}


class TestFrontMatter:
    def test_reads_plain_quoted_and_block_values(self, scan):
        text = (
            "---\n"
            "name: sample\n"
            'description: "Quoted: with a colon"\n'
            "other: >-\n  folded\n  across lines\n"
            "disable-model-invocation: true\n"
            "---\nbody\n"
        )

        fields = scan.parse_front_matter(text)

        assert fields["name"] == "sample"
        assert fields["description"] == "Quoted: with a colon"
        assert fields["other"] == "folded across lines"
        assert fields["disable-model-invocation"] == "true"

    def test_returns_nothing_without_front_matter(self, scan):
        assert scan.parse_front_matter("just text\n") == {}


class TestPluginSkills:
    def test_user_plugin_enabled_is_listed(self, scan, tmp_path):
        home, project = tmp_path / "home", tmp_path / "project"
        path = install_plugin(home, "sdlc@market", {"scope": "user"})
        write_skill(path / "skills" / "commit", "commit")
        enable(home / "settings.json", sdlc__market=True)

        skills = scan.list_skills(home, project)

        assert names(skills) == {("sdlc", "commit")}

    def test_disabled_or_unlisted_plugin_is_skipped(self, scan, tmp_path):
        home, project = tmp_path / "home", tmp_path / "project"
        for key in ("off@market", "unlisted@market"):
            path = install_plugin(home, key, {"scope": "user"})
            write_skill(path / "skills" / "one", "one")
        enable(home / "settings.json", off__market=False)

        assert scan.list_skills(home, project) == []

    def test_project_scoped_plugin_applies_only_to_its_project(self, scan, tmp_path):
        home, project, other = tmp_path / "home", tmp_path / "project", tmp_path / "other"
        path = install_plugin(home, "local@market", {"scope": "project", "projectPath": str(project)})
        write_skill(path / "skills" / "one", "one")
        enable(project / ".claude" / "settings.json", local__market=True)

        assert names(scan.list_skills(home, project)) == {("local", "one")}
        assert scan.list_skills(home, other) == []

    def test_manifest_skill_paths_replace_the_skills_folder(self, scan, tmp_path):
        home, project = tmp_path / "home", tmp_path / "project"
        path = install_plugin(
            home, "nested@market", {"scope": "user"}, manifest={"skills": ["./skills/group/listed"]}
        )
        write_skill(path / "skills" / "group" / "listed", "listed")
        write_skill(path / "skills" / "group" / "unlisted", "unlisted")
        enable(home / "settings.json", nested__market=True)

        assert names(scan.list_skills(home, project)) == {("nested", "listed")}

    def test_flags_user_only_skills(self, scan, tmp_path):
        home, project = tmp_path / "home", tmp_path / "project"
        path = install_plugin(home, "p@market", {"scope": "user"})
        write_skill(path / "skills" / "deploy", "deploy", "disable-model-invocation: true\n")
        write_skill(path / "skills" / "plan", "plan")
        enable(home / "settings.json", p__market=True)

        user_only = {s["name"]: s["user_only"] for s in scan.list_skills(home, project)}

        assert user_only == {"deploy": True, "plan": False}


class TestOwnSkills:
    def test_lists_personal_and_project_skills_without_a_plugin(self, scan, tmp_path):
        home, project = tmp_path / "home", tmp_path / "project"
        write_skill(home / "skills" / "mine", "mine")
        write_skill(project / ".claude" / "skills" / "local", "local")

        assert names(scan.list_skills(home, project)) == {("", "mine"), ("", "local")}

    def test_ignores_hidden_and_synced_folders(self, scan, tmp_path):
        home, project = tmp_path / "home", tmp_path / "project"
        write_skill(home / "skills" / ".trash", "trashed")
        write_skill(home / "skills" / "synced" / "uuid" / "docx", "docx")

        assert scan.list_skills(home, project) == []

    def test_lists_a_skill_once_when_the_project_is_the_claude_home(self, scan, tmp_path):
        home = tmp_path / ".claude"
        write_skill(home / "skills" / "mine", "mine")

        assert len(scan.list_skills(home, tmp_path)) == 1
