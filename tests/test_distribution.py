import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SDLC = ROOT / "sdlc"


def read(path):
    return path.read_text(encoding="utf-8")


def test_personal_defaults():
    source = ROOT / "instructions/global.md"
    preferences = read(source)
    for phrase in ("pnpm", "PowerShell", "28 characters", "Co-Authored-By"):
        assert phrase in preferences


def test_claude_distribution():
    marketplace = json.loads(read(ROOT / ".claude-plugin/marketplace.json"))
    assert marketplace["name"] == "alexcr97"
    assert marketplace["plugins"][0]["source"] == "./sdlc"
    assert json.loads(read(SDLC / ".claude-plugin/plugin.json"))["name"] == "sdlc"
    skills = list(SDLC.glob("skills/*/SKILL.md"))
    assert len(skills) == 23
    explicit = {
        p.parent.name for p in skills if "disable-model-invocation: true" in read(p)
    }
    assert explicit == {"setup", "import"}
    for path in skills + list(ROOT.glob("skills/*/SKILL.md")):
        header = read(path).split("---", 2)[1]
        assert f"name: {path.parent.name}\n" in header
        assert "description:" in header


def test_policy_matches_authoritative_block():
    policy = read(SDLC / "shared/connections.md")
    rule = ROOT / "instructions/rules/connections.md"
    block = policy[policy.index("<!-- connections-rule:start -->") :]
    assert read(rule) == block
    assert "claude plugin list --json" in block and "installPath" in block
    assert "sdlc:query" in block and "client catalog" in block


def test_live_checkout_import_is_a_supported_connection_destination():
    directive = "@instructions/rules/connections.md"
    assert directive in read(ROOT / "CLAUDE.md").splitlines()
    assert directive in read(SDLC / "shared/adapters/claude-code.md")


def test_runtime_and_native_catalog():
    catalog = json.loads(read(ROOT / ".agents/plugins/marketplace.json"))
    assert catalog["name"] == "alexcr97"
    (plugin,) = catalog["plugins"]
    assert plugin["source"] == {"source": "local", "path": "./sdlc"}
    manifest = json.loads(read(SDLC / "plugin.json"))
    assert manifest["name"] == plugin["name"] == "sdlc"
    assert manifest["$schema"].endswith("/1.0.0/plugin.schema.json")
    assert manifest["version"]
    # The Claude marketplace follows the Git revision on each update.
    assert "version" not in json.loads(read(SDLC / ".claude-plugin/plugin.json"))
    for path in SDLC.glob("skills/*/SKILL.md"):
        body = read(path)
        assert "../../shared/runtime.md" in body
        metadata = path.parent / "agents/openai.yaml"
        if path.parent.name in ("setup", "import"):
            assert "explicit user invocation" in body
            assert (
                read(metadata).strip() == "policy:\n  allow_implicit_invocation: false"
            )
    for path in [*SDLC.glob("skills/**/*.md"), *SDLC.glob("shared/**/*.md")]:
        if "adapters" in path.parts:
            continue
        for token in (
            "CLAUDE_PLUGIN_ROOT",
            "$ARGUMENTS",
            "AskUserQuestion",
            "PushNotification",
            "ToolSearch",
            "Skill tool",
            ".claude/skills/",
            "~/.claude/",
            "plugins/marketplaces/",
        ):
            assert token not in read(path), (path, token)
    companion = read(SDLC / "shared/companions.md")
    assert "codex plugin add" in companion and "**Missing**" in companion


def test_sequential_handoff(tmp_path):
    import os
    import shutil
    import subprocess
    import sys

    def resolve(host, *args):
        cli = tmp_path / host / "shared/sdlc.py"
        return json.loads(
            subprocess.check_output(
                [sys.executable, str(cli), "resolve", *args],
                env={**os.environ, "SDLC_HOME": str(tmp_path / "shared tickets")},
            )
        )

    for host in ("claude", "codex"):
        shutil.copytree(
            SDLC / "shared",
            tmp_path / host / "shared",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
    created = resolve("claude", "--new", "--title", "Sample task")
    folder = Path(created["paths"]["ticket_dir"])
    folder.mkdir(parents=True)
    resumed = resolve("codex", "local:sample-task")
    assert resumed["exists"] and Path(resumed["paths"]["ticket_dir"]) == folder
    (folder / "journal").mkdir()
    (folder / "journal/entry.md").write_text("checkpoint")
    back = resolve("claude", "local:sample-task")
    assert (
        Path(back["paths"]["ticket_dir"]) / "journal/entry.md"
    ).read_text() == "checkpoint"


def test_agent_review_boundaries(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(SDLC / "shared"))
    from sdlclib.review_rules import is_personal

    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "custom"))
    assert is_personal(tmp_path / "custom/AGENTS.md")
    assert is_personal(Path.home() / ".claude/CLAUDE.md")
    assert is_personal(Path.home() / ".gemini/config/AGENTS.md")
    assert not is_personal(tmp_path / "project/AGENTS.md")
