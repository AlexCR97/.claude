---
name: connect
description: Sets up a connection to an external database or API (a directory holding a descriptor the model reads and a secrets file it never opens), the surface it reaches (what a system exposes, in any environment) or an environment (a deployment target naming its member connections and the products that deploy there), or checks the existing ones, and keeps the always-loaded rule that carries the policy. Use when asked to set up or check a connection, a surface or an environment, or when the user agrees to an offer to set one up, or when another sdlc skill hands one over. Using a connection is /sdlc:query, and a mention of a database or API alone is not a request to set one up.
argument-hint: "new [<system, surface or environment>] [ship] | check"
---

# Connect

Read the [runtime](../../shared/runtime.md) first. Resolve `{sdlc}` from this skill before using paths.

Set up or check a connection, a surface or an environment as the invocation asks.

- **A surface** is a directory, `{surfaces home}/{name}/`. Its `surface.json` says what a system exposes (its `kind`, `specs` and `keywords`), the same in every environment.
- **A connection** is a directory, `{connections home}/{profile}/`: one surface reached in one environment as one identity. It holds a descriptor (`connection.json`) naming its surface and optional instructions (`instructions.md`), which the model reads, and an optional secrets file (`.env`), which it never opens. `/sdlc:query` and the `connection` verb use both without the model ever seeing a secret.
- **An environment** is a directory, `{environments home}/{name}/`. Its `environment.json` states whether it is production and names its member connections. The products that deploy there name it in their `product.json`.

Run scripts as `python "{sdlc}/shared/sdlc.py" <verb>` (`python3` where that is the interpreter's name). Read these before anything else:

- `{sdlc}/shared/connections.md`: the policy, the connection format and the `connection` verb;
- `{sdlc}/shared/surfaces.md`: the surface format, its kinds and the `surface` verb;
- `{sdlc}/shared/environments.md`: the environment format and the `environment` verb.

Terms mean what `{sdlc}/GLOSSARY.md` says.

Whoever invoked this skill, nothing is written before the developer's explicit yes to the full preview ([ADR 0028](../../docs/adr/0028-connect-is-model-invokable.md)). It is the only writer of `connection.json`, `surface.json` and `environment.json`; `/sdlc:deploy` and `/sdlc:prove-setup` hand their creation to it.

## Inputs

- **`new [<system, surface or environment>]`**: set up one connection, one surface or one environment. The words, if any, name what it reaches (`billing qa database`, `Stripe API`), what a system exposes (`the billing web app`) or the environment (`billing qa`, `staging`).
- **`check`**: report on every connection, every surface, every environment and the rule.
- **`ship`**: the [ship flag](../../shared/conventions.md#ship-runs). It waives neither the yes to the preview nor the developer's confirmation of a new environment's production mark; asking for them is a wait.
- No argument: ask which of the two, with `new` first.

### Invoked by another skill

The caller passes `new <name>` and leaves the answers it settled in the conversation.

- **Handed answers count as what the request gave**, so the interview asks only what is still open.
- **A hand-off never settles two things**: the yes to the full preview, and a new environment's production mark. A handed mark is a proposal: show it with its reason, for the developer to confirm or correct. A yes to the caller's own preview is not a yes to this one.
- **Under `ship`, ask once.** Put a proposal for every open answer in the preview instead of asking one by one, and state the production mark plainly, so one yes confirms it all. A system no profile reaches is named in the report, not offered as a new connection.
- **Finish by returning to the caller.** After verifying, report, with the name the item was written under, which may differ from the one passed, and the caller carries on; it does not wait for the secrets to be filled in here. A no is reported to it as nothing written.

## Mode: new

1. **Decide the kind.** Read the request and suggest which it means:
   - a connection when it names one system to reach, usually in one place (a database, an API, a tool, `billing qa database`);
   - a surface when it names what a system exposes wherever it runs (`the billing API`, `the admin web app`), with nothing yet to reach it through;
   - an environment when it names a place work is deployed and runs (`qa`, `staging`, `dev cluster`) or several systems together.

   Say the suggestion and why in one line, and confirm it before the interview, unless the calling skill stated the kind. A request that fits neither, or both, is asked outright.
2. **Interview** for the kind, as [New connection](#new-connection), [New surface](#new-surface) or [New environment](#new-environment) says.
3. **Preview, then one yes per write set.** Show exactly what will be written: each directory, each descriptor's full text, each secrets file's lines (placeholders only), each config-file change and the file it joins, and the rule file when it is missing or stale. Wait for an explicit yes to the whole preview; anything else writes nothing. A change to the preview needs a new showing.
4. **Write**, as the kind's section says, then the rule (step 5 below).
5. **Write the rule.** `~/.claude/rules/connections.md` holds the text between the `connections-rule` markers of `connections.md`, with the markers, copied verbatim. It holds no path of one machine, so it is the same file everywhere and the developer may commit it. Overwrite only a file that holds those markers or does not exist; say so and stop for any other.
6. **Verify.** Run `connection check`, `connection list`, `surface check`, `surface list`, `environment check` and `environment list` (each `connection list` with `--context` when one was used). Report the new item's row:
   - for a connection: its surface and kind, production mark and what decided it, its environment or registry entry, the keywords (its own with its surface's and environment's), the specs and the public values. Missing secrets are expected until the developer fills them in; say that.
   - for a surface: its kind, specs, keywords and the connections naming it. A surface no connection names yet is warned about; say that is expected until one does.
   - for an environment: its production mark, its members and each member's production mark (which the environment now decides), and the products that name it.

### New connection

1. **Interview**, in chat, one question at a time and only what the request left out:
   - **Its surface**: what it reaches. Run `surface list` and propose the surface whose name, kind or keywords match. When none does, the surface is new: interview it as [New surface](#new-surface) says, and it joins this connection's preview. Read `{sdlc}/shared/connections/{kind}.md` for the surface's kind when the plugin ships one.
   - **The profile name**: a lowercase slug that says the surface and the environment (`billing-qa-api` for `billing-api` in `billing-qa`), proposed from the answers. It must not already exist: run `connection list`, and when it does, stop and say the connection is edited by hand, never overwritten.
   - **Its environment, if any.** Run `environment list` and propose the environment whose name or keywords match the profile, if one does; `local`, this machine, is always listed and is never production. Joining one stays optional. A member takes its environment's production mark, so the next question is skipped.
   - **Whether it is production**, for a connection outside any environment. Apply the name rule of `connections.md` to the proposed name, show what it decides, and ask only to confirm or correct it. An unrecognised name is production. Write `"production"` only when the developer overrides the name's reading.
   - **Keywords, optional**: the words and phrases the developer uses for this connection alone in conversation (`billing qa`), proposed from the answers so far. They go in `keywords`; the surface's and the environment's join them, so repeat neither.
   - **The public values**: the endpoints and settings that are not secret, such as `BASE_URL`, `TOKEN_URL` and a scope for a `rest` surface, or a host, port and database name. Ask for them in chat; they go in the descriptor's `public` object. A value that is a credential, or a name that says so (`TOKEN`, `KEY`, `SECRET`, `PASSWORD`), goes to the secrets file instead, as does a client id or a username, which sit beside secrets.
   - **The secret key names**, never their values, by the surface's kind:
     - `rest`: the keys of its authentication scheme (`ACCESS_TOKEN`, `API_KEY`, `CLIENT_ID` with `CLIENT_SECRET`, or `BASIC_USER` with `BASIC_PASSWORD`, as `rest.md` lists them);
     - `database`: a connection string (`CONNECTION_STRING`, `DATABASE_URL` or `MONGODB_URI`) or `DB_USER` and `DB_PASSWORD`;
     - `generic`: the variable the tool reads.

     A public API needs none, and then no secrets file is written.
   - **Whether a project's own env file supplies them** (`.env.qa`): then the descriptor names it with `"env_file": "<path>"`, absolute or `~`, and the secrets file holds no copy.
   - **Where it is registered**, for a connection outside any environment, if anywhere: a namespace or product (`namespace/product`). A member needs no registry entry: every product naming its environment sees it.
2. **Write the connection**, after the yes, and first its surface when it is new, as [New surface](#new-surface) says. Create `{connections home}/{profile}/` and write `connection.json` in it: a JSON object of `surface`, then only the optional keys that were given (`production`, `env_file`, `keywords`, `public`), indented two spaces.
   - Write no `instructions.md`. It holds only what is critical to using the surface in this environment or as this identity, which `/sdlc:query` finds by using it and saves there on the developer's yes.
   - When it has secrets, write `.env` in the same directory, holding one empty line `NAME=` per secret key, never a value. Tell the developer which file and which keys to fill in themselves, in an editor, and stop short of reading it back.
   - The home is `~/.sdlc/.connections` or `$SDLC_CONNECTIONS_HOME` (`connection list` reports it as `home`); create it if it is missing.
3. **Join its environment**, when one was chosen: read that environment's `environment.json`, keep every other key, and append the profile to its `connections`. `local` with no directory yet gets `{environments home}/local/environment.json` holding only `connections`.
4. **Write the registry entry**, when one was asked for. Read the config file first (`~/.sdlc/{namespace}/namespace.json` or `{namespace}/{product}/product.json`; it holds no secret), keep every other key, and add `{"profile": ..., "production": ...}` to `connections`, leaving out what was not asked for and replacing an entry of the same profile. A product's list replaces its namespace's, so say when this one will hide the namespace's, and repeat the namespace's entries in it when they should stay. Then run `resolve --new --title check` (with `--context` when the session has one): a non-zero exit names the file at fault; fix it and run it again.
5. **Print the suggested permission entries and edit nothing.** For the developer to add to their own `settings.json`, as suggestions to adapt to its permission syntax:
   - a deny for reading env files (`Read(**/.env*)`, and `Read(~/.sdlc/.connections/*/.env)` using the real path);
   - an ask for `connection run` against each production connection.

   The descriptors and the instructions stay readable. Say plainly that this skill never edits `settings.json`.
6. **Recommend read-only credentials** for a production connection, in one line: the runner cannot tell a write, so a credential that cannot write is the guard that holds.

### New surface

1. **Interview**, in chat, only what the request left out:
   - **The name**: a lowercase slug in the profile-name rule that says the system and what it exposes, with no environment in it (`billing-api`, `admin-web`), proposed from the request. It must not already exist: run `surface list`, and when it does, stop and say a surface is edited by hand, never overwritten.
   - **Its kind**: `rest` for an HTTP API, `database` for a SQL or NoSQL database, `web` for a web application's pages, `generic` for any other command line tool, or `cli`, `desktop`, `mobile`, `library` or `queue`, or a name of the developer's own ([Kinds](../../shared/surfaces.md#kinds)).
   - **Specs, optional**: `https://` URLs or paths to its OpenAPI files or documentation, as many as it has. A path is absolute, `~`, or relative to the surface directory, where a spec downloaded from behind a login belongs. They go in `specs`.
   - **Keywords, optional**: the words and phrases the developer uses for this system in conversation, whatever the environment (`billing`, `invoices`, `orders api`). They go in `keywords`.
2. **Write the surface**, after the yes. Create `{surfaces home}/{name}/` and write `surface.json` in it: a JSON object of `kind`, then `specs` and `keywords` when given, indented two spaces. The home is `~/.sdlc/.surfaces` (`surface list` reports it as `home`); create it if it is missing.
   - Write no `instructions.md`. It holds what is true of using the surface in every environment, which `/sdlc:query` and `/sdlc:prove-setup` find and save there on the developer's yes.

### New environment

1. **Interview**, in chat, only what the request left out, and propose everything in one preview:
   - **The name**: a lowercase slug in the profile-name rule (`billing-qa`), proposed from the request. It must not already exist: run `environment list`, and when it does, go on as [An existing environment](#an-existing-environment) says: only its name is added to the products that lack it. `local` is the exception, reserved and always listed: its name is never added to a product, and a request for this machine joins a connection to it, as step 3 of [New connection](#new-connection) says.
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
   - For each product, read its `product.json`, keep every other key, and add the name to `environments` unless it is there already. Then run `resolve --new --title check --context {namespace}/{product}`: a non-zero exit names the file at fault; fix it and run it again.

#### An existing environment

An environment that exists is never overwritten: its own files stay as they are, and a change to them is made by hand. A product that deploys there and does not name it yet only needs the name.

1. Run `environment check`. When it reports a problem with this environment's `environment.json`, such as a missing or invalid file or no `production` mark, name the file for the developer to fix by hand and write nothing: a deployment there could reach production unasked. A problem with a member alone, such as one with no connection directory on this machine, leaves the mark known: show it in the preview and go on.
2. Settle the products, as [New environment](#new-environment) says. When each one names it already, say so and write nothing.
3. Preview each product's `environments` with the name in its place in promotion order, beside the environment's production mark and members as `environment list` reports them. The mark stands, whatever a calling skill proposed.
4. After the yes, write each product as step 2 of [New environment](#new-environment) says, and nothing else of the environment.

## Mode: check

1. Run `connection list` (with `--context` when the session has one) and `connection check`. Report one line per connection: name, surface and kind, production mark and its source, its environment or registered or neither, instructions or not, each problem and warning. A registered profile with no directory on this machine is a gap to name.
2. A problem that names a directory with no `connection.json` is a connection that is not defined yet. Offer to write its descriptor (ask for its surface, creating it as [New surface](#new-surface) says when it is new, and for the production mark, keywords and public values the developer wants in it), show the text, and write it on one yes. A connection that names no surface, or one that does not exist, is reported with the fix: name its surface in its `connection.json` by hand, after creating a missing one with `new`.
3. Run `surface list` and `surface check`. Report one line per surface: name, kind, the connections naming it, instructions or not, each problem and warning.
4. Run `environment list` and `environment check`. Report one line per environment: name, production mark, members, the products that name it, instructions or not, and each problem. Report each product that names an environment that does not exist, and offer to set it up as [New environment](#new-environment) says. For an environment no product names, `local` aside, say that `new <environment>` adds its name to one.
5. Check the rule: `~/.claude/rules/connections.md` exists, holds the markers, equals the marked block of `connections.md` verbatim, and the `sdlc.py` that block names exists (`$HOME/.claude/plugins/marketplaces/alexcr97/sdlc/shared/sdlc.py`). Report each of these that fails. A stale rule is rewritten after one yes, as in step 5 of Mode: new.
6. Report names and public values only. Never open a `.env`, never print a secret, and never run a command through a connection: that is `/sdlc:query`.

## Report

What was written (each path), what the developer must do themselves (fill in the secrets, add the permission entries, run `/sdlc:prove-setup` to make a new environment provable), the check's result, and anything left undone.

## Invariants

- Never ask for, read, print or store a secret. A secrets file is written with empty placeholders, and only key names and public values are ever read.
- Never open a `.env` file, whether a connection's `.env` or the file `env_file` names, with a file tool or a shell command; `connection check` and `connection list` are the only way.
- Never overwrite an existing connection, surface or environment. Never edit `settings.json` or any permission file.
- Writes only, each after the developer's yes to its preview, which no calling skill and no ship flag gives in their place:
  - a new connection directory with its descriptor and secrets file, or a missing descriptor in an existing directory;
  - a new surface directory with its descriptor;
  - a new environment directory with its descriptor, `local`'s holding only its members;
  - a new member appended to an environment's `connections`;
  - a `connections` entry in a namespace or product config file, or the name of a new or an existing environment in a product's `environments`;
  - the rule file.
- Never writes any `instructions.md`: a surface's and a connection's are `/sdlc:query`'s and `/sdlc:prove-setup`'s, an environment's is `/sdlc:prove-setup`'s.
- Never run a command through a connection, and never reach an external system.
