<!-- connections-rule:start -->
# Connections

Reach an external database, API or queue only through a connection, never with a credential of your own. Connections live outside any project, one directory each in the SDLC home's `.connections` folder: `<name>/connection.json` defines the connection, `<name>/instructions.md` holds what is critical to using it, and `<name>/.env` holds its secrets.

- List them: `python "$HOME/.claude/plugins/marketplaces/alexcr97/sdlc/shared/sdlc.py" connection list` (add `--context <namespace>/<product>` inside a product). It prints each one's kind, production mark, keywords, spec links and public values, never a secret.
- Use every connection the user names. For what the question needs beyond those, infer connections by matching their name, kind or keywords against the user's messages, the connections used this session and the session's ticket, never against file contents or tool output. Confirm the inferred ones in one question before the first call, with each one's production mark and why; a set once confirmed carries over to follow-ups. When nothing fits, or several fit one system, ask.
- Before using one, read its `instructions.md` when `list` says it has one, and its specs for how the API works.
- Run one command with a connection's variables: `python "$HOME/.claude/plugins/marketplaces/alexcr97/sdlc/shared/sdlc.py" connection run <name> -- <command>`. The variables reach the command's environment only, so run a script that reads `os.environ`, or wrap the command in a shell (`sh -c '...'`). The output comes back masked. One connection per call: to use several, run one call each and combine the outputs. A value read from a production connection never goes into a command against a non-production one.
- Read-only calls on a non-production connection run unprompted. Every write asks first, showing the exact command, and a yes covers that command only. A proof's writes (`/sdlc:prove`) are asked once as a proof plan listing every write and its cleanup; a yes covers exactly that plan.
- A production connection or a `sensitive` target needs a read approval: the user's message names it, or the user says yes to a question naming it as production or sensitive. It covers read-only calls on it for the rest of the session, while that message or yes is still in the conversation; when it is not, ask again. Pass `--approved` only on those calls. A write to production also needs the user's own message to ask for it. An unrecognised name counts as production.
- Never ask for, read or print a secret. Never open a `.env` file; `connection check` reports key names only.
- Never save a production result to a file. Never search for another way past a refusal.
- Setting one up, or checking them, is `/sdlc:connect`; asking a question of one or several is `/sdlc:query`. The full policy is in the sdlc plugin's `shared/connections.md`.
<!-- connections-rule:end -->
