---
name: prove-setup
description: Makes an environment of a product provable at T5 by agreeing, in a grilling interview, how a proof acts there as a real user or consumer would, then writing the environment's instructions that /sdlc:prove reads, and handing any missing environment or connection to /sdlc:connect. Use when asked to set up proving for an environment, or when /sdlc:prove reports that an environment needs setup to reach T5.
argument-hint: "[<environment>] [<ticket reference> | <namespace>/<product>]"
---

# Prove setup

Make the environment `$ARGUMENTS` names provable, so `/sdlc:prove` can reach T5 there: through the system's real entry point, observed where its real consumer reads, as a proof identity. Run scripts as `python "${CLAUDE_PLUGIN_ROOT}/shared/sdlc.py" <verb>` (`python3` where that is the interpreter's name). The tiers are `${CLAUDE_PLUGIN_ROOT}/shared/proofs.md`, the environment format `${CLAUDE_PLUGIN_ROOT}/shared/environments.md`, the connection formats and policy `${CLAUDE_PLUGIN_ROOT}/shared/connections.md` and the kind docs beside it. Terms mean what `${CLAUDE_PLUGIN_ROOT}/GLOSSARY.md` says.

An environment is set up for proving when it has member connections that reach the systems a proof uses, and an `instructions.md` that says how to act there as a real user or consumer. Nothing else records it. The instructions belong to the environment, never to a connection: a connection's instructions hold only facts about using its system, true for any task.

## Inputs

- **The environment**: a name, matched case-insensitively against the names in the product's `environments`. Absent: list them and ask which. A name the product does not list, or that does not exist yet, is set up in step 4.
- **The product**: from a ticket reference (`resolve <reference>`), or `{namespace}/{product}`, else the ticket this session has been working on, with `--context {namespace}[/{product}]` when the session has one. A ticket in a fallback product (`default`) has no product to set up: say so and stop.
- **No `ship` mode.** Setup is an interview with the developer and writes they approve; a ship run never invokes it, and `/sdlc:prove` under `ship` reports the shortfall instead.

## Steps

1. **Read what exists.** `resolve` for the names in the product's `environments`, `environment list` and `environment check` for the environment's production mark, members, products and instructions, and `connection list --context {namespace}/{product}` and `connection check` for each member's kind, keywords and public values (never a secret). Read the environment's `instructions.md`, and each member's. Say what is already in place and what is missing for T5: the environment itself, the product naming it, a member for each system a proof reaches, and the instructions.
2. **Grill the setup.** Run the grilling skill [`companions.md`](../../shared/companions.md) names for this interview, with the Skill tool, handing it this design tree as the subject, the facts from step 1 as known, and the rule that it asks only what the facts leave open:
   - **The real entry point**: how a user or consumer reaches the system in this environment: a web application's URL, an API's base URL and client, an asynchronous operation's trigger (a scheduler, a workflow engine, an operator's command).
   - **The real consumer and where it reads**: the page, the API response, or the store the consumer reads an asynchronous operation's output from.
   - **The proof identity**: whether one exists, and if not, who creates it and how (an account in the application, a service principal, a scoped token), with only the rights the real consumer holds. It is dedicated to proving or scoped to this environment, never the developer's own account.
   - **Sign-in**: scripted (username and password, client credentials, a token) or interactive (SSO or MFA: the developer signs in once in the browser pane, or saves a Playwright storage state).
   - **Test data and cleanup**: which records a proof may create or change, how they are marked (a prefix, a test tenant), and how each is undone.
   - **Writes that are off limits**: anything that emails, messages or notifies real people, moves money, or touches shared configuration.
   - **Production**: the environment's `production` mark when it exists; for a new one, what `/sdlc:connect` will be asked to state.

   Without the companion, put the same tree to the developer as one numbered list of proposed answers, drawn from the facts of step 1, to confirm or correct.

   Settle the answers into one member connection per system the proof reaches (a `browser` for the pages, a `rest` for the API, a `database` or `generic` for the store or the trigger), reusing a connection that already reaches that system in this environment. A fact about using one system that the grilling turned up (how its token is obtained, a header it needs) is not for the environment: offer it to that connection's instructions as `/sdlc:query` offers its findings.
3. **Preview, then one yes.** Show exactly what will be written:
   - the environment's `instructions.md` lines;
   - for `/sdlc:connect` to set up, each missing environment, product name and connection, with what the grilling settled for it (kind, `keywords`, `specs`, `public` values, secret key names, membership).

   The instructions hold only what the next proof would otherwise fail on or waste calls finding out, as [What goes in the instructions](../../shared/environments.md#what-goes-in-the-instructions) says: the entry points, where the consumer reads, the proof identities and the member each acts through, the test data and its cleanup, the writes allowed and those off limits. Never a ticket's specifics: an asynchronous operation or folder one ticket uses belongs in its plan and proof plan. Wait for an explicit yes to the whole preview; a change needs a new showing.
4. **Hand creation to `/sdlc:connect`.** It is the only writer of environments and connections, and it is explicit-only. Ask the developer to type:
   - `/sdlc:connect new <environment>` for a missing environment, with the product to name it and its members;
   - `/sdlc:connect new <system>` for each missing connection, as a member of this environment.

   Give what step 3 settled as its answers. Wait for them to say it is done, then run `environment check` and `connection check`: anything still missing is reported and the run stops.
5. **Write the instructions.** In the environment's directory (`environment list` reports it), write `instructions.md`, or append the new lines to an existing one and correct any that proved wrong. Keep it under 200 lines.
6. **Hand over what only the developer can do**: create the proof identity where it does not exist, fill each `.env` that `/sdlc:connect` named (file and keys) in an editor, and for an interactive sign-in, sign the identity in once in the browser pane or save its storage state. Wait for them to say it is done.
7. **Check it.** Run `environment check` and `connection check`: the environment and every member are valid and their secret key names are present. Then run `/sdlc:prove` on one read-only claim the developer names (a page loads signed in, an API call returns the identity's data, the store is readable), with `--env` this environment and `--tier T5`, and the ticket when one was given. Without one, its record goes to the environment's `proofs/`. Report its verdict: proved means the environment is set up; anything else names what is still missing.

## Report

The environment and its production mark, its members with their kind and what each reaches, what `/sdlc:connect` set up, the instruction lines written, what the developer did by hand, and the check's verdict.

## Invariants

- Never asks for, reads, prints or stores a secret, and never opens a `.env` file.
- Never creates an account, a service principal or a token: the developer does, outside the session.
- Never writes an environment's `environment.json`, a connection's files or a product's config: `/sdlc:connect` does.
- Writes only the environment's `instructions.md`, after the yes to its preview, and a connection's instructions only on a separate yes, with facts about using that system.
- Never puts a ticket's specifics in the environment's instructions.
- Never uses the developer's own account as a proof identity.
