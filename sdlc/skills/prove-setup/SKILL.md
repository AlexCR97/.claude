---
name: prove-setup
description: Makes an environment of a product provable at T5 by agreeing, in a grilling interview, how a proof acts there as a real user or consumer would, then writing the connections, proof-identity placeholders, instructions and environment links that /sdlc:prove reads. Use when asked to set up proving for an environment, or when /sdlc:prove reports that an environment needs setup to reach T5.
argument-hint: "[<environment>] [<ticket reference> | <namespace>/<product>]"
---

# Prove setup

Make the environment `$ARGUMENTS` names provable, so `/sdlc:prove` can reach T5 there: through the system's real entry point, observed where its real consumer reads, as a proof identity. Run scripts as `python "${CLAUDE_PLUGIN_ROOT}/shared/sdlc.py" <verb>` (`python3` where that is the interpreter's name). The tiers are `${CLAUDE_PLUGIN_ROOT}/shared/proofs.md`, the connection formats and policy `${CLAUDE_PLUGIN_ROOT}/shared/connections.md` and the kind docs beside it. Terms mean what `${CLAUDE_PLUGIN_ROOT}/GLOSSARY.md` says.

An environment is set up when the product's registry links connections to it whose instructions say how a proof acts there. Nothing else records it.

## Inputs

- **The environment**: a name, matched case-insensitively against the product's `environments`. Absent: list them and ask which.
- **The product**: from a ticket reference (`resolve <reference>`), or `{namespace}/{product}`, else the ticket this session has been working on, with `--context {namespace}[/{product}]` when the session has one. A ticket in a fallback product (`default`) has no product to set up: say so and stop.
- **No `ship` mode.** Setup is an interview with the developer and writes they approve; a ship run never invokes it, and `/sdlc:prove` under `ship` reports the shortfall instead.

## Steps

1. **Read what exists.** `resolve` for the product's `environments` and `connections` registry, and `connection list --context {namespace}/{product}` and `connection check` for each connection's kind, production mark, linked environment, keywords and public values (never a secret). Read the `instructions.md` of each connection already linked to the environment. When the environment is not in the product's list, it is recorded in step 4, as `/sdlc:deploy` records environments. Say what is already in place and what is missing for T5.
2. **Grill the setup.** Invoke `mattpocock-skills:grilling` with the Skill tool, handing it this design tree as the subject, the facts from step 1 as known, and the rule that it asks only what the facts leave open:
   - **The real entry point**: how a user or consumer reaches the system in this environment: a web application's URL, an API's base URL and client, a job's trigger (a scheduler, a workflow engine, an operator's command).
   - **The real consumer and where it reads**: the page, the API response, or the store the consumer reads a job's output from.
   - **The proof identity**: whether one exists, and if not, who creates it and how (an account in the application, a service principal, a scoped token), with only the rights the real consumer holds. It is dedicated to proving or scoped to this environment, never the developer's own account.
   - **Sign-in**: scripted (username and password, client credentials, a token) or interactive (SSO or MFA: the developer signs in once in the browser pane, or saves a Playwright storage state).
   - **Test data and cleanup**: which records a proof may create or change, how they are marked (a prefix, a test tenant), and how each is undone.
   - **Writes that are off limits**: anything that emails, messages or notifies real people, moves money, or touches shared configuration.
   - **Production**: whether this environment is production, read from the product's list or the name rule of `connections.md`.

   Settle the answers into one connection per system the proof reaches (a `browser` for the pages, a `rest` for the API, a `database` or `generic` for the store or the trigger), reusing an existing connection where one already reaches that system in this environment.
3. **Preview, then one yes.** Show exactly what will be written: each new connection directory with its `connection.json` (kind, `keywords`, `specs`, `public` values) and its `.env` placeholder lines (key names only, from the kind doc's table), each connection's `instructions.md` lines, the registry entries in `product.json` linking each connection to the environment, and the environment entry when it is new. The instructions hold only what the next proof would otherwise fail on or waste calls finding out, as [What goes in the instructions](../../shared/connections.md#what-goes-in-the-instructions) says: how sign-in works, the test-data convention and its cleanup, the writes that are off limits, the entry point and where the consumer reads. Wait for an explicit yes to the whole preview; a change needs a new showing.
4. **Write.** In the connections home (`connection list` reports it as `home`):
   - A new connection: its directory, `connection.json` as `/sdlc:connect` writes one, and `.env` with one empty `NAME=` line per secret key, never a value.
   - An existing connection: only its `instructions.md`, appending the new lines and correcting any that proved wrong; never its descriptor, which the developer edits.
   - `product.json`: read it, keep every other key, add the environment to `environments` when new (with its production mark), and add or replace each `{"profile": ..., "environment": ...}` entry under `connections`. A product's list replaces its namespace's: repeat the namespace's entries that should stay, and say so. Then run `resolve --new --title check` (with `--context`); a non-zero exit names the problem: fix it and run it again.
5. **Hand over what only the developer can do**: create the proof identity where it does not exist, fill each `.env` named (file and keys) in an editor, and for an interactive sign-in, sign the identity in once in the browser pane or save its storage state. Wait for them to say it is done.
6. **Check it.** Run `connection check`: every connection is valid and its secret key names are present. Then run `/sdlc:prove` on one read-only claim the developer names (a page loads signed in, an API call returns the identity's data, the store is readable), with `--env` this environment and `--tier T5`. Report its verdict: proved means the environment is set up; anything else names what is still missing.

## Report

The environment and its production mark, each connection written or reused with its kind and what it reaches, the registry entries, what the developer did by hand, and the check's verdict.

## Invariants

- Never asks for, reads, prints or stores a secret, and never opens a `.env` file: placeholders are written empty and only key names are read.
- Never creates an account, a service principal or a token: the developer does, outside the session.
- Never overwrites an existing `connection.json` or `.env`; an existing connection gains instructions only.
- Writes only after the yes to its preview: new connection directories, instruction lines, and the product's `environments` and `connections` entries.
- Never uses the developer's own account as a proof identity.
