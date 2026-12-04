---
name: connect
description: Sets up a connection to an external database or API (a directory holding a descriptor the model reads and a secrets file it never opens) or an environment (a deployment target naming its member connections and the products that deploy there), or checks the existing ones, and keeps the always-loaded rule that carries the policy. Use when asked to connect a new data source or API, add a connection or an environment, or check them.
disable-model-invocation: true
argument-hint: "new [<system or environment>] | check"
---

# Connect

Set up or check a connection or an environment as `$ARGUMENTS` asks.

- **A connection** is a directory, `{connections home}/{profile}/`. It holds a descriptor (`connection.json`) and optional instructions (`instructions.md`), which the model reads, and an optional secrets file (`.env`), which it never opens. `/sdlc:query` and the `connection` verb use both without the model ever seeing a secret.
- **An environment** is a directory, `{environments home}/{name}/`. Its `environment.json` states whether it is production and names its member connections. The products that deploy there name it in their `product.json`.

Run scripts as `python "${CLAUDE_PLUGIN_ROOT}/shared/sdlc.py" <verb>` (`python3` where that is the interpreter's name). Read these before anything else:

- `${CLAUDE_PLUGIN_ROOT}/shared/connections.md`: the policy, the connection format and the `connection` verb;
- `${CLAUDE_PLUGIN_ROOT}/shared/environments.md`: the environment format and the `environment` verb.

Terms mean what `${CLAUDE_PLUGIN_ROOT}/GLOSSARY.md` says.

This skill is explicit-only (`disable-model-invocation`): it writes connection and environment files and a global rule, so it runs only when the developer types it. It is the only writer of `connection.json` and `environment.json`; `/sdlc:deploy` and `/sdlc:prove-setup` hand their creation to it.

## Inputs

- **`new [<system or environment>]`**: set up one connection or one environment. The words, if any, name what it reaches (`billing database`, `Stripe API`) or the environment (`billing qa`, `staging`).
- **`check`**: report on every connection, every environment and the rule.
- No argument: ask which of the two, with `new` first.

## Mode: new

1. **Decide the kind.** Read the request and suggest which it means:
   - a connection when it names one system to reach (a database, an API, a tool);
   - an environment when it names a place work is deployed and runs (`qa`, `staging`, `dev cluster`) or several systems together.

   Say the suggestion and why in one line, and confirm it before the interview. A request that fits neither, or both, is asked outright.
2. **Interview** for the kind, as [New connection](#new-connection) or [New environment](#new-environment) says.
3. **Preview, then one yes per write set.** Show exactly what will be written: each directory, each descriptor's full text, each secrets file's lines (placeholders only), each config-file change and the file it joins, and the rule file when it is missing or stale. Wait for an explicit yes to the whole preview; anything else writes nothing. A change to the preview needs a new showing.
4. **Write**, as the kind's section says, then the rule (step 5 below).
5. **Write the rule.** `~/.claude/rules/connections.md` holds the text between the `connections-rule` markers of `connections.md`, with the markers, copied verbatim. It holds no path of one machine, so it is the same file everywhere and the developer may commit it. Overwrite only a file that holds those markers or does not exist; say so and stop for any other.
6. **Verify.** Run `connection check`, `connection list`, `environment check` and `environment list` (each `list` with `--context` when one was used). Report the new item's row:
   - for a connection: kind, production mark and what decided it, its environment or registry entry, the keywords, the specs and the public values. Missing secrets are expected until the developer fills them in; say that.
   - for an environment: its production mark, its members and each member's production mark (which the environment now decides), and the products that name it.

### New connection

1. **Interview**, in chat, one question at a time and only what the request left out:
   - **What it reaches and its kind**: `rest` for an HTTP API, `database` for a SQL or NoSQL database, `generic` for any other command line tool, or a name of the developer's own. Read the matching `${CLAUDE_PLUGIN_ROOT}/shared/connections/{kind}.md` when the plugin ships one.
   - **The profile name**: a lowercase slug that says system and environment (`billing-qa`), proposed from the answers. It must not already exist: run `connection list`, and when it does, stop and say the connection is edited by hand, never overwritten.
   - **Its environment, if any.** Run `environment list` and propose the environment whose name or keywords match the profile, if one does. A member takes its environment's production mark, so the next question is skipped.
   - **Whether it is production**, for a connection outside any environment. Apply the name rule of `connections.md` to the proposed name, show what it decides, and ask only to confirm or correct it. An unrecognised name is production. Write `"production"` only when the developer overrides the name's reading.
   - **Keywords, optional**: the words and phrases the developer uses for this system in conversation (`billing`, `invoices`, `orders api`), proposed from the answers so far. They go in `keywords`.
   - **Specs, optional**: `https://` URLs or paths to the API's OpenAPI files or documentation, as many as it has. A path is absolute, `~`, or relative to the connection directory, where a spec downloaded from behind a login belongs. They go in `specs`.
   - **The public values**: the endpoints and settings that are not secret, such as `BASE_URL`, `TOKEN_URL` and a scope for a `rest` connection, or a host, port and database name. Ask for them in chat; they go in the descriptor's `public` object. A value that is a credential, or a name that says so (`TOKEN`, `KEY`, `SECRET`, `PASSWORD`), goes to the secrets file instead, as does a client id or a username, which sit beside secrets.
   - **The secret key names**, never their values:
     - `rest`: the keys of its authentication scheme (`ACCESS_TOKEN`, `API_KEY`, `CLIENT_ID` with `CLIENT_SECRET`, or `BASIC_USER` with `BASIC_PASSWORD`, as `rest.md` lists them);
     - `database`: a connection string (`CONNECTION_STRING`, `DATABASE_URL` or `MONGODB_URI`) or `DB_USER` and `DB_PASSWORD`;
     - `generic`: the variable the tool reads.

     A public API needs none, and then no secrets file is written.
   - **Whether a project's own env file supplies them** (`.env.qa`): then the descriptor names it with `"env_file": "<path>"`, absolute or `~`, and the secrets file holds no copy.
   - **Where it is registered**, for a connection outside any environment, if anywhere: a namespace or product (`namespace/product`). A member needs no registry entry: every product naming its environment sees it.
2. **Write the connection**, after the yes. Create `{connections home}/{profile}/` and write `connection.json` in it: a JSON object of `kind`, then only the optional keys that were given (`production`, `env_file`, `specs`, `keywords`, `public`), indented two spaces.
   - Write no `instructions.md`. It holds only what is critical to using the system, true for any task, which `/sdlc:query` finds by using it and saves there on the developer's yes.
   - When it has secrets, write `.env` in the same directory, holding one empty line `NAME=` per secret key, never a value. Tell the developer which file and which keys to fill in themselves, in an editor, and stop short of reading it back.
   - The home is `~/.sdlc/.connections` or `$SDLC_CONNECTIONS_HOME` (`connection list` reports it as `home`); create it if it is missing.
3. **Join its environment**, when one was chosen: read that environment's `environment.json`, keep every other key, and append the profile to its `connections`.
4. **Write the registry entry**, when one was asked for. Read the config file first (`~/.sdlc/{namespace}/namespace.json` or `{namespace}/{product}/product.json`; it holds no secret), keep every other key, and add `{"profile": ..., "production": ...}` to `connections`, leaving out what was not asked for and replacing an entry of the same profile. A product's list replaces its namespace's, so say when this one will hide the namespace's, and repeat the namespace's entries in it when they should stay. Then run `resolve --new --title check` (with `--context` when the session has one): a non-zero exit names the file at fault; fix it and run it again.
5. **Print the suggested permission entries and edit nothing.** For the developer to add to their own `settings.json`, as suggestions to adapt to its permission syntax:
   - a deny for reading env files (`Read(**/.env*)`, and `Read(~/.sdlc/.connections/*/.env)` using the real path);
   - an ask for `connection run` against each production connection.

   The descriptors and the instructions stay readable. Say plainly that this skill never edits `settings.json`.
6. **Recommend read-only credentials** for a production connection, in one line: the runner cannot tell a write, so a credential that cannot write is the guard that holds.

### New environment

1. **Interview**, in chat, only what the request left out, and propose everything in one preview:
   - **The name**: a lowercase slug in the profile-name rule (`billing-qa`), proposed from the request. It must not already exist: run `environment list`, and when it does, stop and say an environment is edited by hand, never overwritten.
   - **Whether it is production**: required and stated, never left to the name. Apply the name rule of `connections.md` to propose it, and ask to confirm or correct it. It gates deploys, proofs and every member connection.
   - **Keywords, optional**: the words the developer uses for it in conversation (`staging`, `billing qa`).
   - **Its members**: run `connection list` and propose every profile whose name or keywords match the environment's.
     - A profile another environment already lists cannot join: name it and the environment that has it.
     - A system the environment needs and no profile reaches is offered as a new connection. Each one accepted is interviewed as [New connection](#new-connection) says, after this environment's yes, and joins it as it is written.
     - Say when joining changes a member's production mark: the environment now decides it.
   - **The products that name it**: by default the session context's product. Each one listed has the name appended to its `product.json` `environments`, in promotion order (development before QA before production).
2. **Write the environment**, after the yes:
   - Create `{environments home}/{name}/` and write `environment.json` in it: a JSON object of `production`, then `connections` and `keywords` when given, indented two spaces. The home is `~/.sdlc/.environments` (`environment list` reports it as `home`); create it if it is missing.
   - Write no `instructions.md` and no `proofs/`: `/sdlc:prove-setup` writes the instructions, and a proof makes its own directory.
   - For each product, read its `product.json`, keep every other key, and add the name to `environments`. Then run `resolve --new --title check --context {namespace}/{product}`: a non-zero exit names the file at fault; fix it and run it again.

## Mode: check

1. Run `connection list` (with `--context` when the session has one) and `connection check`. Report one line per connection: name, kind, production mark and its source, its environment or registered or neither, instructions or not, each problem and warning. A registered profile with no directory on this machine is a gap to name.
2. A problem that names a directory with no `connection.json` is a connection that is not defined yet. Offer to write its descriptor (ask for the kind, and for the production mark, keywords, specs and public values the developer wants in it), show the text, and write it on one yes.
3. Run `environment list` and `environment check`. Report one line per environment: name, production mark, members, the products that name it, instructions or not, and each problem. Report each product that names an environment that does not exist, and offer to set it up as [New environment](#new-environment) says.
4. Check the rule: `~/.claude/rules/connections.md` exists, holds the markers, equals the marked block of `connections.md` verbatim, and the `sdlc.py` that block names exists (`$HOME/.claude/plugins/marketplaces/alexcr97/sdlc/shared/sdlc.py`). Report each of these that fails. A stale rule is rewritten after one yes, as in step 5 of Mode: new.
5. Report names and public values only. Never open a `.env`, never print a secret, and never run a command through a connection: that is `/sdlc:query`.

## Report

What was written (each path), what the developer must do themselves (fill in the secrets, add the permission entries, run `/sdlc:prove-setup` to make a new environment provable), the check's result, and anything left undone.

## Invariants

- Never ask for, read, print or store a secret. A secrets file is written with empty placeholders, and only key names and public values are ever read.
- Never open a `.env` file, whether a connection's `.env` or the file `env_file` names, with a file tool or a shell command; `connection check` and `connection list` are the only way.
- Never overwrite an existing connection or environment. Never edit `settings.json` or any permission file.
- Writes only, each after the yes to its preview:
  - a new connection directory with its descriptor and secrets file, or a missing descriptor in an existing directory;
  - a new environment directory with its descriptor;
  - a new member appended to an environment's `connections`;
  - a `connections` entry in a namespace or product config file, or a name in a product's `environments`;
  - the rule file.
- Never writes an environment's `instructions.md`: that is `/sdlc:prove-setup`.
- Never run a command through a connection, and never reach an external system.
