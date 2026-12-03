<!-- connections-rule:start -->
# Connections

Reach an external database, API or queue only through a connection, never with a credential of your own. Connections live outside any project, one directory each in the SDLC home's `.connections` folder: `<name>/connection.json` defines the connection, `<name>/instructions.md` holds what is critical to using it, and `<name>/.env` holds its secrets.

- List them: `python "$HOME/.claude/plugins/marketplaces/alexcr97/sdlc/shared/sdlc.py" connection list` (add `--context <namespace>/<product>` inside a product). It prints each one's kind, production mark, keywords, spec links and public values, never a secret.
- Pick the connection whose name, kind or keywords fit what the conversation is about; when more than one fits, ask which.
- Before using one, read its `instructions.md` when `list` says it has one, and its specs for how the API works.
- Run one command with a connection's variables: `python "$HOME/.claude/plugins/marketplaces/alexcr97/sdlc/shared/sdlc.py" connection run <name> -- <command>`. The variables reach the command's environment only, so run a script that reads `os.environ`, or wrap the command in a shell (`sh -c '...'`). The output comes back masked.
- Read-only calls on a non-production connection run unprompted. Every write asks first, showing the exact command, and a yes covers that command only.
- A production connection is reached only when the user's current message names it, and stays read-only unless that message asks for the write; then pass `--approved`. An unrecognised name counts as production.
- Never ask for, read or print a secret. Never open a `.env` file; `connection check` reports key names only.
- Never save a production result to a file. Never search for another way past a refusal.
- Setting one up, or checking them, is `/sdlc:connect`; asking a question of one is `/sdlc:query`. The full policy is in the sdlc plugin's `shared/connections.md`.
<!-- connections-rule:end -->
