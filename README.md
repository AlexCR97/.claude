# Agents

Personal engineering preferences and seven standalone skills for Claude Code
and Codex, plus a separately installable [SDLC plugin](sdlc/README.md).
Antigravity supports the personal installation on an opt-in basis.

## Install personal files

Use Python 3.11+ in a normal checkout outside the runtime directories.
If Git currently manages your Claude home, follow the
[migration guide](docs/installation/migration.md) first.

```powershell
python scripts/install.py --all --dry-run
python scripts/install.py --all
python scripts/verify.py
```

| Target | Global instructions | Skills | SDLC |
| --- | --- | --- | --- |
| Claude Code | `~/.claude/CLAUDE.md` | `~/.claude/skills` | Native plugin |
| Codex | `~/.codex/AGENTS.md` | `~/.agents/skills` | Native plugin |
| Antigravity | `~/.gemini/config/AGENTS.md` | `~/.gemini/config/skills` | Unverified, excluded |

Use `--agent claude`, `--agent codex` or `--agent antigravity` for one
target. Both `--all` and default verification cover the first two only.
The installer uses default home locations. A custom runtime home needs
manual placement. Restart each client after installation.

The installer copies files by default. With `--mode link`, unchanged source
files use file symlinks. Generated instructions and translated skill headers
are still written as files. Windows needs symlink permission for link mode.
Rerun the installer after updates, including in link mode. It backs up
and removes obsolete managed files if unchanged. Rerunning also recovers
interrupted updates and records matching connection policy refreshes.
Verification and dry runs leave the ownership record untouched.

Review conflicts before proceeding. An existing different file blocks that
agent's installation. With `--all`, other agents still run and any failure
returns a nonzero exit code. Back up conflicting files and reconcile them
manually. Identical existing files remain unmanaged. The installer skips Claude entirely when the source
is the live Claude home. It never copies user settings, hooks, credentials or
SDLC tickets. State and previous managed versions live under
`~/.local/state/alexcr97-agents/<agent>/`.

Use `python scripts/install.py --agent codex --uninstall --dry-run` to
preview removal, then omit `--dry-run`. Modified managed files block removal
until reconciled. Other files and marketplace plugins remain in place.

## Install SDLC separately

From the repository root, register one marketplace per client. Use the local
source below for a development checkout. For a published release substitute
the GitHub owner and repository for the local directory.

```powershell
claude plugin marketplace add .
claude plugin install sdlc@alexcr97

codex plugin marketplace add (Get-Location).Path
codex plugin add sdlc@alexcr97
```

Do not also copy SDLC skills into personal discovery directories.
Check that each client lists 23 SDLC skills and that setup and import require
explicit invocation. Plugin-only users should run the connect skill in check
mode to verify the global connection policy in each client. Review its preview
before approving a change. Restart the client after any policy update.

Use the same SDLC home in both clients. Finish the first session's writes,
then explicitly resume its ticket in the second. Avoid concurrent updates to
one ticket. The [runtime guide](sdlc/shared/runtime.md) covers permissions and
handoffs. [Companions](sdlc/shared/companions.md) are optional.

## Development

Edit [personal defaults](instructions/global.md), [rules](instructions/rules)
and [skills](skills) at their source. The marked policy in
[sdlc/shared/connections.md](sdlc/shared/connections.md) must match the
dedicated connections rule. Bump the portable manifest version in
`sdlc/plugin.json` for Codex releases. Leave the Claude manifest unversioned
so the Git marketplace uses the commit revision for updates.
See [the architecture decision](docs/adr/0001-portable-agents.md).

```powershell
python -m pytest -q sdlc/tests tests scripts/migrate-remote-plans/tests
claude plugin validate ./sdlc
claude plugin validate .claude-plugin/marketplace.json
```

See [client checks](docs/installation/checks.md) for manual acceptance tests.
