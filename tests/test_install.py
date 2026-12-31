import json
import sys
from pathlib import Path

import pytest

from scripts import install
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
    policy = (
        entry.parent / "rules/powershell-profile.md" if agent == "claude" else entry
    )
    for command in ("mongosh", "mongodump", "temporal", "kubectl"):
        assert command in policy.read_text(encoding="utf-8")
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


@pytest.mark.parametrize("after_replace", [False, True])
def test_interrupted_update_recovers_before_or_after_replace(
    tmp_path, monkeypatch, after_replace
):
    entry = Path(".codex/AGENTS.md")
    target = tmp_path / entry
    record = tmp_path / ".local/state/alexcr97-agents/codex/files.json"
    sources = {entry: b"original"}
    monkeypatch.setattr(install, "outputs", lambda *_: sources)
    assert manage("codex", tmp_path)
    sources[entry] = b"new"
    write = install.write

    def interrupted(path, data):
        if path == target:
            assert json.loads(record.read_text())["pending"]["hash"] == install.digest(
                data
            )
            if after_replace:
                write(path, data)
            raise OSError("simulated interruption")
        write(path, data)

    with monkeypatch.context() as patch:
        patch.setattr(install, "write", interrupted)
        with pytest.raises(OSError, match="interruption"):
            manage("codex", tmp_path)
    sources[entry] = b"next version"
    assert manage("codex", tmp_path)
    assert target.read_bytes() == sources[entry]
    assert "pending" not in json.loads(record.read_text())
    assert manage("codex", tmp_path, uninstall=True)


def test_refresh_reconciles_only_existing_ownership(tmp_path, monkeypatch):
    rule = Path(".claude/rules/connections.md")
    other = Path(".claude/rules/references.md")
    sources = {rule: b"old"}
    monkeypatch.setattr(install, "outputs", lambda *_: sources)
    assert manage("claude", tmp_path)
    sources.update({rule: b"refreshed", other: b"unmanaged"})
    for relative, content in sources.items():
        (tmp_path / relative).write_bytes(content)
    record = tmp_path / ".local/state/alexcr97-agents/claude/files.json"
    before = record.read_bytes()
    assert manage("claude", tmp_path, dry_run=True)
    assert manage("claude", tmp_path, verify=True)
    assert before == record.read_bytes()
    assert manage("claude", tmp_path)
    assert manage("claude", tmp_path, uninstall=True)
    assert not (tmp_path / rule).exists()
    assert (tmp_path / other).read_bytes() == b"unmanaged"


def test_retired_files_checked_backed_up_and_removed(tmp_path, monkeypatch):
    old = Path(".agents/skills/old/app.md")
    new = Path(".agents/skills/new/app.md")
    sources = {old: b"content"}
    monkeypatch.setattr(install, "outputs", lambda *_: sources)
    assert manage("codex", tmp_path)
    sources[new] = sources.pop(old)
    assert not manage("codex", tmp_path, verify=True)
    assert manage("codex", tmp_path, dry_run=True)
    assert (tmp_path / old).exists()
    (tmp_path / old).write_bytes(b"user edit")
    assert not manage("codex", tmp_path)
    assert not (tmp_path / new).exists()
    assert (tmp_path / old).read_bytes() == b"user edit"
    (tmp_path / old).write_bytes(b"content")
    assert manage("codex", tmp_path)
    assert not (tmp_path / old).exists()
    assert (tmp_path / new).read_bytes() == b"content"
    backups = tmp_path / ".local/state/alexcr97-agents/codex/backups"
    (backup,) = backups.glob("*/" + old.as_posix())
    assert backup.read_bytes() == b"content"
    monkeypatch.setattr(install, "outputs", lambda *_: pytest.fail("requires source"))
    assert manage("codex", tmp_path, uninstall=True)
    assert not (tmp_path / new).exists()


@pytest.mark.parametrize(
    "key", ["../outside", ".codex/engineering/../../other", ".codex/config.toml"]
)
def test_record_cannot_remove_unrelated_files(tmp_path, key):
    folder = tmp_path / ".local/state/alexcr97-agents/codex"
    folder.mkdir(parents=True)
    (folder / "files.json").write_text(json.dumps({"files": {key: "x"}}))
    with pytest.raises(ValueError, match="Invalid installation path"):
        manage("codex", tmp_path, uninstall=True)


@pytest.mark.parametrize("verify", [True, False])
@pytest.mark.parametrize("error", [ValueError, OSError])
def test_all_reports_failed_agent_and_continues(monkeypatch, capsys, verify, error):
    calls = []

    def manage_one(agent, home, **options):
        calls.append((agent, options["verify"]))
        if agent == "claude":
            raise error("unavailable")
        return True

    monkeypatch.setattr(install, "manage", manage_one)
    monkeypatch.setattr(sys, "argv", ["script", "--all"])
    assert install.main(verify=verify) == 1
    assert calls == [("claude", verify), ("codex", verify)]
    assert "claude: unavailable" in capsys.readouterr().err
