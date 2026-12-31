import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SDLC = ROOT / "sdlc"


def read(path):
    return path.read_text(encoding="utf-8")


def test_personal_defaults():
    source = ROOT / "instructions/global.md"
    preferences = read(source if source.exists() else ROOT / "CLAUDE.md")
    for phrase in ("pnpm", "PowerShell", "28 characters", "Co-Authored-By"):
        assert phrase in preferences


def test_claude_distribution():
    marketplace = json.loads(read(ROOT / ".claude-plugin/marketplace.json"))
    assert marketplace["name"] == "alexcr97"
    assert marketplace["plugins"][0]["source"] == "./sdlc"
    assert json.loads(read(SDLC / ".claude-plugin/plugin.json"))["name"] == "sdlc"
    skills = list(SDLC.glob("skills/*/SKILL.md"))
    assert len(skills) == 23
    explicit = {p.parent.name for p in skills if "disable-model-invocation: true" in read(p)}
    assert explicit == {"setup", "import"}
    for path in skills + list(ROOT.glob("skills/*/SKILL.md")):
        header = read(path).split("---", 2)[1]
        assert f"name: {path.parent.name}\n" in header
        assert "description:" in header


def test_policy_matches_authoritative_block():
    policy = read(SDLC / "shared/connections.md")
    rule = ROOT / "instructions/rules/connections.md"
    assert read(rule if rule.exists() else ROOT / "rules/connections.md").strip() in policy
