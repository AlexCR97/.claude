---
name: prove
description: Proves that a ticket's acceptance criteria, a pull request's behaviour or a stated claim hold in the most realistic setting it can reach, and reports a verdict per claim with the tier of evidence and how it was checked. Use when asked to prove, demonstrate or show that a change works for real, not to re-check earlier statements (fact-check) or to run the build before saying done.
argument-hint: "[<ticket reference> | <pull request> | \"<claim>\"] [--env <environment>] [--tier <T0-T5>] [ship]"
---

# Prove

Read the [runtime](../../shared/runtime.md) first. Resolve `{sdlc}` from this skill before using paths.

Prove what the invocation names: turn it into claims and settle each one with the most realistic check this session can reach. Run scripts as `python "{sdlc}/shared/sdlc.py" <verb>` (`python3` where that is the interpreter's name). The tiers, verdicts and report are `{sdlc}/shared/proofs.md`; read it first. Terms mean what `{sdlc}/GLOSSARY.md` says.

## Inputs

- **The target**, one of:
  - a ticket reference, resolved with `resolve <reference>` (with `--context {namespace}[/{product}]` when the session has one);
  - a pull request: a URL, `owner/repo#n` or a number in the current repository, read with `gh pr view`;
  - a claim in quotes.

  Absent: the ticket this session has been working on, else ask what to prove. A ticket reference followed by quoted claims, as `implement` and a ship run pass a plan's Proof steps, proves only those claims of the ticket.
- **`--env <environment>`**: the environment to prove in, matched case-insensitively against the names in `config.environments` in `resolve` for a ticket's product, or against `environment list` for a target with no product; or `local`, the reserved environment for this machine. Absent: the environment chosen in step 3.
- **`--tier <T0-T5>`**: the lowest tier the user accepts. A claim that cannot reach it is not checked lower: it is reported unproven, with what it would need.
- **`ship`**: the [ship flag](../../shared/conventions.md#ship-runs), never part of the target. Under it the claim list and the environment are decisions, not questions, and only connections the invocation or the ticket names, or the members of the environment, are used ([ADR 0014](../../docs/adr/0014-a-ship-run-proves-after-deploying.md)).

## Steps

1. **Read the target.** A ticket: `sync <reference>` (with `--context`) first, then its mirror under `raw/` or its `raw/ticket.md`, preferring the acceptance criteria field, and its `plan.md` Workspace for where the code is. A pull request: its body, its commits and its diff stat. A claim: the text.
2. **List the claims** as [Claims](../../shared/proofs.md#claims) says, or take the quoted claims given, and show them in one numbered list. Wait for the user to confirm or correct them; under `ship`, show them and go on, as a decision. A ticket whose criteria are missing or `TODO` has them agreed first, never assumed:
   - **Propose.** Read the behaviours of the pull requests its plan's `## Pull requests` section lists, or `sync` finds, with `gh pr view`, and the plan's phases when it has a `plan.md`. Each is a proposal to accept, correct or drop, never a claim on its own. With neither, ask the user for the criteria.
   - **Agree.** Run the grilling skill [`companions.md`](../../shared/companions.md) names, with the proposals as its starting point. Without the companion, show one numbered list of proposed criteria and ask the user to confirm or correct each.
   - **Write them to the ticket.** A remote ticket: run `/sdlc:submit <reference>` to edit its acceptance criteria to the agreed list; its preview and its yes decide the write. A local ticket: show its `raw/ticket.md` with the `## Acceptance Criteria` section replacing `TODO` by the agreed list, and write it after a yes. Then read the claims from the ticket again.
   - **Declined.** A no to the write still proves the agreed criteria. The claim list and the record say they are not on the ticket.
   - **Under `ship`**, nothing grills and nothing is written: the claims are decided from the ticket's description and its pull requests' behaviours, each a decision, and the claim list and the record mark them not agreed with the developer.
3. **Choose the environment and its connections.** Under `--env local`, the proof stays on this machine: use `local`'s members and instructions when it has them (`environment list` always lists it), and skip the rest of this step when it has none. Otherwise run `environment list`, and `connection list --context {namespace}/{product}` for the ticket's product.
   - **The environment**: `--env` when given. Otherwise the highest non-production environment in the product's `environments` (the last one listed before a production one) that has members and an `instructions.md`. Production is used only when `--env` or the user's message names it, under the gates of [Production](../../shared/proofs.md#production). No environment has both: the proof stays local, and the report says so and offers `/sdlc:prove-setup` for the environment that would reach T5 (under `ship`, it names it and offers nothing). Under `--tier` above T3, stop first and offer it.
   - **How to act there**: read the environment's `instructions.md`: which surfaces are entry points and where consumers read, the proof identities, the test data and its cleanup, and the writes allowed and off limits. A write it puts off limits is never planned, whatever the claim needs: the claim is reported unproven, with why.
   - **Its connections**: the environment's members, plus any the user named. Read each one's instructions in their three layers (its surface's, its own, the environment's) and its surface's kind doc, as [`surfaces.md`](../../shared/surfaces.md#what-goes-in-the-instructions) says. A connection is never inferred under `ship`; elsewhere an inferred one is confirmed first, as `/sdlc:query` does.
   - **The gates**: a read-only call on a non-production connection runs unasked; production needs its read approval, a question that names it as production; the writes are approved together in step 5 ([What may run without asking](../../shared/connections.md#what-may-run-without-asking)). Under `ship`, any write or touch of production is a hard stop: checkpoint, notify and wait, as `/sdlc:ship` Waiting says.
4. **Choose a check per claim.** For each, name its entry-point surface and its consumer surface, each resolved to the member connection that reaches it, then the highest tier reachable now, by the method that reaches it:
   - **T5 through a web UI**: [`methods/browser.md`](methods/browser.md), with a connection to a `web` surface, signed in as the proof identity.
   - **T5 and T4 through an API**: [`methods/api.md`](methods/api.md), with a connection to a `rest` surface.
   - **T5 and T4 through stored state**: [`methods/data.md`](methods/data.md), with a connection to a `database` or `generic` surface.
   - **T3, T2, T1**: [`methods/local-run.md`](methods/local-run.md), in the worktree the plan's Workspace lists or the current repository.
   - **T0**: research, for a claim about documented behaviour only; hand it to a research skill when one is installed.
   - **Performance**: a benchmark skill when one is installed and fits, chosen by judgement as [Delegates](../../shared/conventions.md#delegates) says; else a measurement script, its limits stated.

   A committed `probe` script in the workspace that covers a claim is the check for it: run it as [Scripts](../../shared/proofs.md#scripts) says and cite its `--json` evidence.

   Say per claim which tier is the target and why no higher one is reachable. Under `--tier`, a claim whose best reachable tier is below it is not checked: report it unproven with what it would need, and go on with the rest.
5. **Approve the writes.** When any check writes, draft the proof plan as [Proof plans](../../shared/proofs.md#proof-plans) says, show it once, and wait for an explicit yes; under `ship` this is a hard stop. A no leaves those claims unproven; the read-only checks still run. With no write, there is no plan.
6. **Run the checks.** Prefer a script that performs the check and prints what it saw, written under the session's scratchpad; run it only as `{sdlc}/shared/artifacts.md` [Running a script](../../shared/artifacts.md#running-a-script) says. Independent checks may run in parallel, except writes and calls to production, which run one at a time. Calls to a live system go through `connection run`, one connection per call, never with a credential of your own. Capture each one's evidence as it comes. About to write what the approved plan does not list: stop, amend the plan and ask again. Run each write's cleanup once its claim is settled, whatever the verdict. When two or more checks are read-only, on a non-production connection or this machine, and not through the browser, hand each to a check runner [worker](../../shared/workers.md), all dispatched together: it writes its script and raw output straight into the proof's directory, and this skill reads that capture, gives the verdict itself and says each decision the runner returns. The browser, production and `sensitive` targets, writes and every approval stay here.
7. **Re-check every failure** by a second, independent route before calling a claim disproved, as [Verdicts](../../shared/proofs.md#verdicts) says. Disagreeing routes, or an environment that misbehaved, make it inconclusive. The re-check of a read-only claim goes to a fresh check runner, told the claim, the environment, its connections and the route it may not use, and never the first route's output or verdict; its capture is read, the verdict given and each decision it returns said here, as in step 6, a `Blocked` runner's included. A re-check that needs a write, the browser, production or a `sensitive` target runs here.
8. **Report** as [The report](../../shared/proofs.md#the-report) says.
9. **Record it** as [The record](../../shared/proofs.md#the-record) says: with a ticket, the proof's directory under `artifacts/proofs/`; without one, in a non-production environment, under the environment's `proofs/`. Write its `comment.md` as [The proof comment](../../shared/proofs.md#the-proof-comment) says, key points only, each image cropped and beside it, and none from production.
10. **Post it**, unasked, whatever the verdicts: with a ticket, `proof post <reference> --dir <proof directory>` (with `--context`), which posts the proof comment on a remote ticket and keeps it in `proofs/` on a local one; with a pull request and no ticket, `proof post --pr {owner}/{repository}#{n} --dir <proof directory>`. A failed post: report its error and offer one retry of the same command, which re-runs no check; under `ship`, retry once and report the result. Say that `/sdlc:pr` carries the verdicts into the pull request, linking the comment. A retry is safe: `proof post` reads the ticket first and refuses a proof already upstream.
11. **Offer to keep a passing script.** When a passing check is a script, offer once to keep it: as a test when the project already has an end-to-end suite, or as a repository `probe` through `/sdlc:script` when it is a check worth running again in other environments; under `ship`, say what would have been offered and offer nothing.

## Report

The verdict table, the shortfall line for each claim below T5, what was left unproven and why, each write made and whether its cleanup ran, the proof comment's URL (or the file it was kept in, or the post's error), the images it attached and any left out, every decision a check runner returned, and every decision made under `ship`.

## Invariants

- Never reports a claim proved on evidence it did not observe this run: no self-report, no cached output, no "it compiles". A check runner's summary is a self-report: its raw capture is the evidence, and the verdict is this skill's.
- Never rounds an inconclusive claim up, and never calls one disproved on a single route.
- Never edits the code it proves; a failed claim is a finding, reported, not fixed here. It writes only the proof's directory, under the ticket's `artifacts/proofs/` or, without a ticket, the environment's `proofs/`; its check runners' reports, under the ticket's `artifacts/workers/` or, without a ticket, in the proof's directory; the proof comment, through `proof post` alone; agreed acceptance criteria into a local ticket's file, after a yes; and a test only after the user's yes to that offer. A remote ticket's criteria are written by `/sdlc:submit`, never here.
- Never saves a production result.
- Never reads, prints or stores a secret, and reaches a live system only through `connection run`.
- Never writes through a connection outside an approved proof plan, and never touches production without its read approval.
- Never writes on production without a plan that names it, approved after the user asked for a proof there, and never in a way that reaches real people or moves money.
