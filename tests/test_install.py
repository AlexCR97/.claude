from pathlib import Path

import pytest

from scripts.install import TARGETS, manage


@pytest.mark.parametrize("agent", TARGETS)
def test_lifecycle(tmp_path, agent):
    home = tmp_path / "user home"
    entry, skills = (home / path for path in TARGETS[agent])
    assert manage(agent, home, dry_run=True)
    assert not home.exists()
    assert manage(agent, home)
    assert len(list(skills.glob("*/SKILL.md"))) == 7
    assert (skills / "relay/copy-to-clipboard.ps1").exists()
    assert "pnpm" in entry.read_text(encoding="utf-8")
    relay = (skills / "relay/SKILL.md").read_text(encoding="utf-8")
    assert ("allowed-tools:" in relay) == (agent == "claude")
    before = entry.stat().st_mtime_ns
    assert manage(agent, home)
    assert manage(agent, home, verify=True)
    assert entry.stat().st_mtime_ns == before
    other = skills / "user.md"
    other.write_text("custom")
    original = entry.read_bytes()
    entry.write_text("mine")
    assert not manage(agent, home, verify=True)
    assert not manage(agent, home, uninstall=True)
    assert entry.read_text() == "mine"
    entry.write_bytes(original)
    assert manage(agent, home, uninstall=True)
    assert not entry.exists()
    assert other.read_text() == "custom"


def test_unmanaged_conflict(tmp_path):
    entry = tmp_path / ".codex/AGENTS.md"
    entry.parent.mkdir()
    entry.write_text("custom")
    assert not manage("codex", tmp_path)
    assert entry.read_text() == "custom"
    assert not (tmp_path / ".agents").exists()


def test_link_mode(tmp_path):
    try:
        (tmp_path / "probe").symlink_to(Path(__file__))
    except OSError:
        pytest.skip("No file symlink privilege")
    assert manage("codex", tmp_path, mode="link")
    assert (tmp_path / ".agents/skills/relay/copy-to-clipboard.ps1").is_symlink()
    assert manage("codex", tmp_path, verify=True)
    assert manage("codex", tmp_path, uninstall=True)


def test_managed_update_backs_up_previous_content(tmp_path, monkeypatch):
    from scripts import install

    assert manage("codex", tmp_path)
    entry = Path(".codex/AGENTS.md")
    original = (tmp_path / entry).read_bytes()
    changes = install.outputs("codex", tmp_path)
    changes[entry] = original + b"updated"
    monkeypatch.setattr(install, "outputs", lambda *args: changes)
    assert not manage("codex", tmp_path, verify=True)
    assert manage("codex", tmp_path)
    backups = tmp_path / ".local/state/alexcr97-agents/codex/backups"
    (backup,) = backups.glob("*/.codex/AGENTS.md")
    assert backup.read_bytes() == original
    assert (tmp_path / entry).read_bytes() == changes[entry]


def test_claude_checkout_remains_unmanaged(tmp_path, monkeypatch):
    from scripts import install

    root = tmp_path / ".claude"
    monkeypatch.setattr(install, "ROOT", root)
    root.mkdir()
    entry = root / "CLAUDE.md"
    entry.write_text("existing")
    assert manage("claude", tmp_path)
    assert manage("claude", tmp_path, uninstall=True)
    assert list(root.iterdir()) == [entry]
    assert entry.read_text() == "existing"


def test_codex_override_blocks_shadowed_install(tmp_path):
    override = tmp_path / ".codex/AGENTS.override.md"
    override.parent.mkdir()
    override.write_text("existing")
    with pytest.raises(ValueError, match="shadowed"):
        manage("codex", tmp_path)
    assert not (tmp_path / ".agents").exists()
