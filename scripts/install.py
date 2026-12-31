"""Install personal files only. Native marketplaces own SDLC."""

import argparse
import hashlib
import json
import sys
import tempfile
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
    "powershell-profile": "using PowerShell profile helpers on Windows",
    "review-guidelines": "reviewing changes",
}


def outputs(agent, home):
    entry, skills = map(Path, TARGETS[agent])
    rules = ROOT / "instructions/rules"
    adapter = ROOT / "adapters" / agent
    parts = [ROOT / "instructions/global.md", adapter / "instructions.md"]
    files = {}
    if agent == "claude" and ROOT == (home / entry.parent).resolve():
        # The transitional checkout already loads all rules through CLAUDE.md.
        return files
    if agent == "claude":
        for source in [
            rules / "references.md",
            rules / "connections.md",
            adapter / "rules/warp-plugin-hooks.md",
        ]:
            files[entry.parent / "rules" / source.name] = source
    else:
        parts.extend([rules / "references.md", rules / "connections.md"])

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


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(path):
    if path.is_symlink():
        return "link:" + str(path.resolve())
    if path.is_file():
        return digest(path.read_bytes())
    if path.exists():
        raise ValueError(f"Expected a file at {path}")
    return None


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp) / "new"
        if isinstance(data, Path):
            staged.symlink_to(data)
        else:
            staged.write_bytes(data)
        staged.replace(path)


def manage(agent, home, *, mode=None, dry_run=False, uninstall=False, verify=False):
    home = home.resolve()
    state = home / ".local/state/alexcr97-agents" / agent
    record = state / "files.json"
    if record.resolve() != record or (state / "backups").resolve() != state / "backups":
        raise ValueError(f"Redirected state: {record}")
    if agent == "codex" and not uninstall:
        override = home / ".codex/AGENTS.override.md"
        if override.exists() and override.stat().st_size:
            raise ValueError(f"Global preferences shadowed by {override}")
    saved = json.loads(record.read_text(encoding="utf-8")) if record.exists() else {}
    owned = saved.get("files", {})
    mode = mode or saved.get("mode", "copy")
    pending = []
    conflicts = []
    for relative, source in outputs(agent, home).items():
        path = home / relative
        key = relative.as_posix()
        if path.parent.resolve() != path.parent:
            raise ValueError(f"Redirected destination: {path.parent}")
        current = fingerprint(path)
        previous = owned.get(key)
        if uninstall:
            if previous is None:
                continue
            desired = data = None
        elif mode == "link" and isinstance(source, Path):
            if not source.is_file():
                raise FileNotFoundError(source)
            desired, data = "link:" + str(source.resolve()), source
        else:
            data = source.read_bytes() if isinstance(source, Path) else source
            desired = digest(data)
        if current == desired and (previous is None or previous == current):
            continue
        if current is not None and current != previous:
            conflicts.append(path)
            continue
        action = "remove" if uninstall else "update" if current else "add"
        print(action, path)
        pending.append((path, key, current, desired, data))

    for path in conflicts:
        print("conflict", path, file=sys.stderr)
    if conflicts or verify or dry_run:
        return not conflicts and not (verify and pending)

    backup = state / "backups" / str(time_ns())
    for path, key, current, desired, data in pending:
        if fingerprint(path) != current:
            raise ValueError(f"Changed during install: {path}")
        if current:
            if path.is_symlink():
                write(backup / (key + ".link"), str(path.readlink()).encode())
            else:
                write(backup / key, path.read_bytes())
        if uninstall:
            path.unlink(missing_ok=True)
            del owned[key]
        else:
            write(path, data)
            owned[key] = desired
        write(record, json.dumps({"mode": mode, "files": owned}, indent=2).encode())
    if not pending and owned and not uninstall and mode != saved.get("mode"):
        write(record, json.dumps({"mode": mode, "files": owned}, indent=2).encode())
    if not owned and uninstall:
        record.unlink(missing_ok=True)
    return True


def main(verify=False):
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
    try:
        results = [
            manage(name, Path.home(), verify=verify, **args)
            for name in ([agent] if agent else PRIMARY)
        ]
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if all(results):
        print("Personal configuration checks passed." if verify else "Done.")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
