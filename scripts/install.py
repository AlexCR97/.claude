"""Install personal files only. Native marketplaces own SDLC."""

import argparse
import hashlib
import json
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from time import time_ns

ROOT = Path(__file__).resolve().parents[1]
PRIMARY = ("claude", "codex")
TARGETS = {
    "antigravity": (".gemini/config/AGENTS.md", ".gemini/config/skills"),
    "claude": (".claude/CLAUDE.md", ".claude/skills"),
    "codex": (".codex/AGENTS.md", ".agents/skills"),
}
SKILLS = (
    "fact-check",
    "open-with",
    "prune-comments",
    "refine-prompt",
    "relay",
    "terse-mode",
    "unwrap-markdown",
)
RULES = {
    "csharp-conventions": "editing C#",
    "python-conventions": "editing Python",
    "design-patterns": "choosing a design pattern",
    "domain-driven-design": "modeling a domain",
    "solid-principles": "designing or refactoring code",
    "review-guidelines": "reviewing changes",
}


def outputs(agent: str, home: Path) -> dict[Path, Path | bytes]:
    entry, skills = map(Path, TARGETS[agent])
    rules = ROOT / "instructions/rules"
    adapter = ROOT / "adapters" / agent
    parts = [ROOT / "instructions/global.md", adapter / "instructions.md"]
    files: dict[Path, Path | bytes] = {}
    if agent == "claude":
        for source in [
            rules / "references.md",
            rules / "connections.md",
            rules / "powershell-profile.md",
            adapter / "rules/warp-plugin-hooks.md",
        ]:
            files[entry.parent / "rules" / source.name] = source
    else:
        parts.extend(
            [
                rules / "references.md",
                rules / "connections.md",
                rules / "powershell-profile.md",
            ]
        )

    index = ["## Read the following guidance when applicable"]
    for name, condition in RULES.items():
        target = entry.parent / "engineering" / (name + ".md")
        files[target] = rules / target.name
        index.append(f"- When {condition}, read {(home / target).as_posix()!r}.")
    content = [p.read_text(encoding="utf-8").strip() for p in parts]
    files[entry] = ("\n\n".join(content + ["\n".join(index)]) + "\n").encode()

    for name in SKILLS:
        folder = ROOT / "skills" / name
        sources = [folder / "SKILL.md"]
        if (folder / "EXAMPLE.md").is_file():
            sources.append(folder / "EXAMPLE.md")
        if name == "open-with":
            sources.extend(sorted((folder / "apps").glob("*.md")))
        if name == "relay":
            sources.append(folder / "copy-to-clipboard.ps1")
        for source in sources:
            if (
                not source.resolve().is_relative_to(folder.resolve())
                or folder.is_symlink()
            ):
                raise ValueError(f"Unexpected skill link: {source}")
            target = skills / source.relative_to(ROOT / "skills")
            if source != home / target:
                if agent != "claude" and source.name == "SKILL.md":
                    lines = source.read_bytes().splitlines(keepends=True)
                    portable = b"".join(
                        line
                        for line in lines
                        if not line.startswith((b"allowed-tools:", b"argument-hint:"))
                    )
                    files[target] = portable
                else:
                    files[target] = source
    return files


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fingerprint(path: Path) -> str | None:
    if path.is_symlink():
        return "link:" + str(path.resolve())
    if path.is_file():
        return digest(path.read_bytes())
    if path.exists():
        raise ValueError(f"Expected a file at {path}")
    return None


def write(path: Path, data: Path | bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp) / "new"
        if isinstance(data, Path):
            staged.symlink_to(data)
        else:
            staged.write_bytes(data)
        staged.replace(path)


def destination(home: Path, agent: str, key: str) -> Path:
    """Constrain even retired entries in the ownership record to managed locations."""
    relative = Path(key)
    entry, skills = map(Path, TARGETS[agent])
    roots = [skills, entry.parent / "engineering"]
    if agent == "claude":
        roots.append(entry.parent / "rules")
    if (
        relative.anchor
        or ".." in relative.parts
        or relative.as_posix() != key
        or (relative != entry and not any(root in relative.parents for root in roots))
    ):
        raise ValueError(f"Invalid installation path: {key}")
    path = home / relative
    if path.parent.resolve() != path.parent:
        raise ValueError(f"Redirected destination: {path.parent}")
    return path


def payload(source: Path | bytes, mode: str) -> tuple[str, Path | bytes]:
    if mode == "link" and isinstance(source, Path):
        if not source.is_file():
            raise FileNotFoundError(source)
        return "link:" + str(source.resolve()), source
    data = source.read_bytes() if isinstance(source, Path) else source
    return digest(data), data


@dataclass
class Change:
    path: Path
    key: str
    current: str | None
    desired: str | None
    data: Path | bytes | None


def manage(
    agent: str,
    home: Path,
    *,
    mode: str | None = None,
    dry_run: bool = False,
    uninstall: bool = False,
    verify: bool = False,
) -> bool:
    home = home.resolve()
    if agent == "claude" and ROOT == (home / ".claude").resolve():
        # The live checkout is the source, even if an older installation record exists.
        return True
    state = home / ".local/state/alexcr97-agents" / agent
    record = state / "files.json"
    if record.resolve() != record or (state / "backups").resolve() != state / "backups":
        raise ValueError(f"Redirected state: {record}")
    if agent == "codex" and not uninstall:
        override = home / ".codex/AGENTS.override.md"
        if override.exists() and override.stat().st_size:
            raise ValueError(f"Global preferences shadowed by {override}")

    saved = json.loads(record.read_text(encoding="utf-8")) if record.exists() else {}
    if not isinstance(saved, dict) or not isinstance(saved.get("files", {}), dict):
        raise TypeError(f"Invalid installation record: {record}")
    owned: dict[str, str] = saved.get("files", {}).copy()
    mode = mode or saved.get("mode", "copy")
    if mode not in ("copy", "link"):
        raise ValueError(f"Invalid installation mode: {mode}")

    # An interrupted replacement can leave either version on disk. Only accept
    # the intended version if it actually landed, even if the source changed again.
    intent = saved.get("pending")
    if intent is not None:
        if (
            not isinstance(intent, dict)
            or not isinstance(intent.get("key"), str)
            or not isinstance(intent.get("hash"), str)
        ):
            raise ValueError(f"Invalid pending change: {record}")
        key = intent["key"]
        if fingerprint(destination(home, agent, key)) == intent["hash"]:
            owned[key] = intent["hash"]

    sources = (
        {}
        if uninstall
        else {p.as_posix(): src for p, src in outputs(agent, home).items()}
    )
    changes: list[Change] = []
    conflicts = False
    for key in sorted(owned.keys() | sources.keys()):
        path = destination(home, agent, key)
        current = fingerprint(path)
        desired, data = payload(sources[key], mode) if key in sources else (None, None)
        if current == desired:
            if desired is None:
                del owned[key]
            elif key in owned:
                # A connection policy refresh or a pre-journal update may already
                # have applied this change. Never claim identical unmanaged files.
                owned[key] = desired
            continue
        if current is not None and current != owned.get(key):
            print(f"{agent}: conflict {path}", file=sys.stderr)
            conflicts = True
            continue
        action = "remove" if desired is None else "update" if current else "add"
        print(action, path)
        changes.append(Change(path, key, current, desired, data))

    if conflicts or verify or dry_run:
        return not conflicts and not (verify and changes)

    backup = state / "backups" / str(time_ns())
    snapshot = {"mode": mode, "files": owned}
    for change in changes:
        path, key = change.path, change.key
        if fingerprint(path) != change.current:
            raise ValueError(f"Changed during install: {path}")
        if change.current:
            if path.is_symlink():
                write(backup / (key + ".link"), str(path.readlink()).encode())
            else:
                write(backup / key, path.read_bytes())
        if change.data is None:
            path.unlink()
            del owned[key]
        else:
            assert change.desired is not None
            intent = {"key": key, "hash": change.desired}
            write(
                record, json.dumps({**snapshot, "pending": intent}, indent=2).encode()
            )
            write(path, change.data)
            owned[key] = change.desired
    if not owned:
        record.unlink(missing_ok=True)
    elif changes or saved != snapshot:
        write(record, json.dumps(snapshot, indent=2).encode())
    return True


def main(verify: bool = False) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    targets = parser.add_mutually_exclusive_group(required=not verify)
    targets.add_argument("--agent", choices=TARGETS)
    targets.add_argument("--all", action="store_true", help="Claude Code and Codex")
    if not verify:
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--uninstall", action="store_true")
        parser.add_argument("--mode", choices=("copy", "link"))
    args = vars(parser.parse_args())
    agent = args.pop("agent")
    args.pop("all")
    results = []
    for name in [agent] if agent else PRIMARY:
        try:
            results.append(manage(name, Path.home(), verify=verify, **args))
        except (OSError, ValueError, TypeError) as error:
            print(f"{name}: {error}", file=sys.stderr)
            results.append(False)
    if all(results):
        print("Personal configuration checks passed." if verify else "Done.")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
