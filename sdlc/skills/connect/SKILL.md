---
name: connect
description: Sets up a connection to an external database or API, a descriptor the model reads and a secrets file it never opens, or checks the existing ones, and keeps the always-loaded rule that carries the policy. Use when asked to connect a new data source or API, add a connection, or check the connections.
disable-model-invocation: true
argument-hint: "new [<system>] | check"
---

# Connect

Set up or check a connection as `$ARGUMENTS` asks. A connection is a descriptor (`<profile>.md`) that the model reads and a secrets file (`<profile>.env`) that it never opens; `/sdlc:query` and the `connection` verb use both without the model ever seeing a secret. Run scripts as `python "${CLAUDE_PLUGIN_ROOT}/shared/sdlc.py" <verb>` (`python3` where that is the interpreter's name). The policy, the file formats and the verb are `${CLAUDE_PLUGIN_ROOT}/shared/connections.md`; read it before anything else. Terms mean what `${CLAUDE_PLUGIN_ROOT}/GLOSSARY.md` says.

This skill is explicit-only (`disable-model-invocation`): it writes connection files and a global rule, so it runs only when the developer types it.

## Inputs

- **`new [<system>]`**: set up one connection. The system, if named, is what it reaches (`billing database`, `Stripe API`).
- **`check`**: report on every connection and on the rule.
- No argument: ask which of the two, with `new` first.

## Mode: new

1. **Interview**, in chat, one question at a time and only what the request left out:
   - **What it reaches and its kind**: `rest` for an HTTP API, `database` for a SQL or NoSQL database, `generic` for any other command line tool, or a name of the developer's own. Read the matching `${CLAUDE_PLUGIN_ROOT}/shared/connections/{kind}.md` when the plugin ships one.
   - **The profile name**: a lowercase slug that says system and environment (`billing-qa`), proposed from the answers. It must not already exist: run `connection list`, and when it does, stop and say the connection is edited by hand, never overwritten.
   - **The environment and whether it is production.** Apply the name rule of `connections.md` to the proposed name, show what it decides, and ask only to confirm or correct it. An unrecognised name is production. Write `production = ...` only when the developer overrides the name's reading.
   - **A spec, optional**: an `https://` URL or an absolute path to the API's OpenAPI file or documentation. It goes in `spec`.
   - **The public values**: the endpoints and settings that are not secret, such as `BASE_URL`, `TOKEN_URL` and a scope for a `rest` connection, or a host, port and database name. Ask for them in chat; they go in the descriptor's `[public]` table. A value that is a credential, or a name that says so (`TOKEN`, `KEY`, `SECRET`, `PASSWORD`), goes to the secrets file instead, as does a client id or a username, which sit beside secrets.
   - **The secret key names**, never their values: for a `rest` connection the keys of its authentication scheme (`ACCESS_TOKEN`, `API_KEY`, `CLIENT_ID` with `CLIENT_SECRET`, or `BASIC_USER` with `BASIC_PASSWORD`, as `rest.md` lists them); for a `database` one a connection string (`CONNECTION_STRING`, `DATABASE_URL` or `MONGODB_URI`) or `DB_USER` and `DB_PASSWORD`; for a `generic` one the variable the tool reads. A public API needs none, and then no secrets file is written.
   - **Whether a project's own env file supplies them** (`.env.qa`): then the descriptor names it with `env_file = "<path>"` and the secrets file holds no copy.
   - **Where it is registered**, if anywhere: a namespace or product (`namespace/product`), and for a product the environment it links.
2. **Preview, then one yes per write set.** Show exactly what will be written: the descriptor's path and its full text, the secrets file's path and its lines (placeholders only), the registry entry and the config file it joins, and the rule file when it is missing or stale. Wait for an explicit yes to the whole preview; anything else writes nothing. A change to the preview needs a new showing.
3. **Write the connection.** `{connections home}/{profile}.md` with the TOML front matter between `+++` lines (`kind`, then only the optional keys that were given, then `[public]`) and an empty body: the instructions are learned by `/sdlc:query` and saved there on your yes. Then, when it has secrets, `{connections home}/{profile}.env` holding one empty line `NAME=` per secret key, never a value. The home is `~/.sdlc/.connections` or `$SDLC_CONNECTIONS_HOME` (`connection list` reports it as `home`); create the folder if it is missing. Tell the developer which file and which keys to fill in themselves, in an editor, and stop short of reading it back.
4. **Write the registry entry**, when one was asked for. Read the config file first (`~/.sdlc/{namespace}/namespace.json` or `{namespace}/{product}/product.json`; it holds no secret), keep every other key, and add `{"profile": ..., "environment": ..., "production": ...}` to `connections`, leaving out what was not asked for and replacing an entry of the same profile. A product's list replaces its namespace's, so say when this one will hide the namespace's, and repeat the namespace's entries in it when they should stay. Then run `resolve --new --title check` (with `--context` when the session has one): a non-zero exit names the file at fault; fix it and run it again.
5. **Write the rule.** `~/.claude/rules/connections.md` holds the text between the `connections-rule` markers of `connections.md`, with the markers, copied verbatim, with `{SDLC_PY}` replaced by the absolute path that `${CLAUDE_PLUGIN_ROOT}/shared/sdlc.py` names on this machine. Overwrite only a file that holds those markers or does not exist; say so and stop for any other. The rule holds this machine's plugin path, so say that it is local to the machine, and that a plugin update moves the path (`check` finds it stale). Never add it to a repository's ignore file yourself; offer the line.
6. **Print the suggested permission entries and edit nothing.** For the developer to add to their own `settings.json`, as suggestions to adapt to its permission syntax: a deny for reading env files (`Read(**/.env*)`, and `Read(~/.sdlc/.connections/*.env)` using the real path), and an ask for `connection run` against each production connection. The descriptors stay readable. Say plainly that this skill never edits `settings.json`.
7. **Recommend read-only credentials** for a production connection, in one line: the runner cannot tell a write, so a credential that cannot write is the guard that holds.
8. **Verify.** Run `connection check` and `connection list` (with `--context` when one was used) and report the connection's row: kind, production mark and what decided it, registered or not, the spec and the public values. Missing secrets are expected until the developer fills them in; say that.

## Mode: check

1. Run `connection list` (with `--context` when the session has one) and `connection check`, and report one line per connection: name, kind, production mark and its source, registered or not, each problem and warning. A registered profile with no descriptor on this machine is a gap to name.
2. A problem that names a legacy key or a secrets file with no descriptor is a connection from before the descriptor existed. Offer to write its `<profile>.md` (ask for the kind, and for the production mark, spec and public values the developer wants in it), show the text, and write it on one yes. Tell the developer to remove the named legacy lines from the `.env` themselves, since this skill never opens one.
3. Check the rule: `~/.claude/rules/connections.md` exists, holds the markers, equals the marked block of `connections.md` with this machine's path in place of `{SDLC_PY}`, and that path exists. Report each of these that fails. A stale rule is rewritten after one yes, as in step 5 above.
4. Report names and public values only. Never open a `.env`, never print a secret, and never run a command through a connection: that is `/sdlc:query`.

## Report

What was written (each path), what the developer must do themselves (fill in the secrets, add the permission entries), the check's result, and anything left undone.

## Invariants

- Never ask for, read, print or store a secret. A secrets file is written with empty placeholders, and only key names and public values are ever read.
- Never open a `.env` file, whether `<profile>.env` or the file `env_file` names, with a file tool or a shell command; `connection check` and `connection list` are the only way.
- Never overwrite an existing connection file. Never edit `settings.json` or any permission file.
- Writes only: a new descriptor and a new secrets file, a `connections` entry in a namespace or product config file, and the rule file. Each after the yes to its preview.
- Never run a command through a connection, and never reach an external system.
