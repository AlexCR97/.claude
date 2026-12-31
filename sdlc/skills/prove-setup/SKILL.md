---
name: prove-setup
description: Makes an environment of a product provable at T5 by agreeing, in a grilling interview, how a proof acts there as a real user or consumer would, then writing the environment's instructions that /sdlc:prove reads, and handing any missing environment or connection to /sdlc:connect. Use when asked to set up proving for an environment, or when /sdlc:prove reports that an environment needs setup to reach T5.
argument-hint: "[<environment>] [<ticket reference> | <namespace>/<product>]"
---

# Prove setup

Read the [runtime](../../shared/runtime.md) first. Resolve `{sdlc}` from this skill before using paths.

Make the environment the invocation names provable, so `/sdlc:prove` can reach T5 there: through the system's real entry point, observed where its real consumer reads, as a proof identity. Run scripts as `python "{sdlc}/shared/sdlc.py" <verb>` (`python3` where that is the interpreter's name). The tiers are `{sdlc}/shared/proofs.md`, the environment format `{sdlc}/shared/environments.md`, the connection formats and policy `{sdlc}/shared/connections.md` and the kind docs beside it, and the surface format and the three layers of instructions `{sdlc}/shared/surfaces.md`. Terms mean what `{sdlc}/GLOSSARY.md` says.

An environment is set up for proving when it has member connections that reach the surfaces a proof uses, and an `instructions.md` that says how to act there as a real user or consumer: which surfaces are entry points and where consumers read. Nothing else records it. What the interview settles about this environment goes in its instructions; a fact true of using a surface in every environment goes in that surface's; a connection's hold only what is true in its environment or for its identity.

## Inputs

- **The environment**: a name, matched case-insensitively against the names in the product's `environments`. Absent: list them and ask which. A name the product does not list, or that does not exist yet, is set up in step 4.
- **The product**: from a ticket reference (`resolve <reference>`), or `{namespace}/{product}`, else the ticket this session has been working on, with `--context {namespace}[/{product}]` when the session has one. A ticket in a fallback product (`default`) has no product to set up: say so and stop.
- **No `ship` mode.** Setup is an interview with the developer and writes they approve; a ship run never invokes it, and `/sdlc:prove` under `ship` reports the shortfall instead.

## Steps

1. **Read what exists.** `resolve` for the names in the product's `environments`, `environment list` and `environment check` for the environment's production mark, members, products and instructions, `connection list --context {namespace}/{product}` and `connection check` for each member's surface, kind, keywords and public values (never a secret), and `surface list` and `surface check` for those surfaces. Read the instructions in their three layers: each member's surface's, the member's, and the environment's. Say what is already in place and what is missing for T5: the environment itself, the product naming it, a member for each surface a proof reaches, and the instructions.
2. **Grill the setup.** Run the grilling skill [`companions.md`](../../shared/companions.md) names for this interview, through the runtime, handing it this design tree as the subject, the facts from step 1 as known, and the rule that it asks only what the facts leave open:
   - **The real entry point**: the surface a user or operator triggers the work through in this environment, and how: a web application's URL, an API's base URL and client, an asynchronous operation's trigger (a scheduler, a workflow engine, an operator's command).
   - **The real consumer and where it reads**: the surface the consumer reads the result on: the page, the API response, or the store an asynchronous operation's output lands in.
   - **The proof identity**: whether one exists, and if not, who creates it and how (an account in the application, a service principal, a scoped token), with only the rights the real consumer holds. It is dedicated to proving or scoped to this environment, never the developer's own account.
   - **Sign-in**: scripted (username and password, client credentials, a token) or interactive (SSO or MFA: the developer signs in once in the browser pane, or saves a Playwright storage state).
   - **Test data and cleanup**: which records a proof may create or change, how they are marked (a prefix, a test tenant), and how each is undone.
   - **Writes that are off limits**: anything that emails, messages or notifies real people, moves money, or touches shared configuration.
   - **Production**: the environment's `production` mark when it exists; for a new one, what `/sdlc:connect` will be asked to state.

   Without the companion, put the same tree to the developer as one numbered list of proposed answers, drawn from the facts of step 1, to confirm or correct.

   Settle the answers into one member connection per surface the proof reaches (a `web` surface for the pages, a `rest` one for the API, a `database` or `generic` one for the store or the trigger), reusing a surface that already exists and a connection that already reaches it in this environment. A fact about using one surface that the grilling turned up (how its token is obtained, a header it needs) is not for the environment: it goes in that surface's instructions when it holds in every environment, and in the connection's when it holds only here.
3. **Preview, then one yes.** Show the whole setup:
   - the environment's `instructions.md` lines, and each surface's new lines;
   - for `/sdlc:connect` to set up, each missing environment, product name, surface and connection, with what the grilling settled for it (a surface's `kind`, `specs` and `keywords`; a connection's surface, `keywords`, `public` values, secret key names and membership).

   The instructions hold only what the next proof would otherwise fail on or waste calls finding out, as [What goes in the instructions](../../shared/environments.md#what-goes-in-the-instructions) says: the entry points, where the consumer reads, the proof identities and the member each acts through, the test data and its cleanup, the writes allowed and those off limits. Never a ticket's specifics: an asynchronous operation or folder one ticket uses belongs in its plan and proof plan. Wait for an explicit yes to the whole preview; a change needs a new showing. That yes covers writing the instructions lines only: `/sdlc:connect` shows its own preview, and takes its own yes, for what it writes.
4. **Hand creation to `/sdlc:connect`.** It is the only writer of environments, surfaces and connections. Invoke it through the runtime, one call at a time and in this order, with what step 3 settled as its answers:
   - `/sdlc:connect new <environment>` for a missing environment, or one the product does not name yet, with the product to name it and its members;
   - `/sdlc:connect new <system>` for each connection still missing after that, as a member of this environment; a missing surface is created in the same preview.

   A no to one of its previews ends the calls. When the last one returns, run `environment check`, `surface check` and `connection check`: anything of step 3 still missing is reported and the run stops. A secret not filled in yet is not missing here: step 6 waits for it.
5. **Write the instructions.** In the environment's directory (`environment list` reports it), and in each surface's (`surface list` reports it), write `instructions.md`, or append the new lines to an existing one and correct any that proved wrong. Keep each under 200 lines.
6. **Hand over what only the developer can do**: create the proof identity where it does not exist, fill each `.env` that `/sdlc:connect` named (file and keys) in an editor, and for an interactive sign-in, sign the identity in once in the browser pane or save its storage state. Wait for them to say it is done.
7. **Check it.** Run `environment check`, `surface check` and `connection check`: the environment, every member and its surface are valid and their secret key names are present. Then run `/sdlc:prove` on one read-only claim the developer names (a page loads signed in, an API call returns the identity's data, the store is readable), with `--env` this environment and `--tier T5`, and the ticket when one was given. Without one, its record goes to the environment's `proofs/`. Report its verdict: proved means the environment is set up; anything else names what is still missing.

## Report

The environment and its production mark, its members with the surface and kind each reaches, which surfaces are entry points and which consumers, what `/sdlc:connect` set up, the instruction lines written, what the developer did by hand, and the check's verdict.

## Invariants

- Never asks for, reads, prints or stores a secret, and never opens a `.env` file.
- Never creates an account, a service principal or a token: the developer does, outside the session.
- Never writes an environment's `environment.json`, a surface's `surface.json`, a connection's files or a product's config: `/sdlc:connect` does.
- Writes only the environment's `instructions.md` and its surfaces' `instructions.md`, after the yes to its preview, and a connection's instructions only on a separate yes, with facts that hold only in this environment or for its identity.
- Never puts a ticket's specifics in the environment's instructions.
- Never uses the developer's own account as a proof identity.
