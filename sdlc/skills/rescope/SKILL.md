---
name: rescope
description: Re-scopes a ticket whose plan exists when late requirements change its deliverable and acceptance criteria, even after its pull request opened or merged, writing the ticket first and then the plan, keeping delivered work, and recording it in the journal. Use when asked to re-scope a ticket, or when new requirements reshape a planned, implemented or merged ticket.
argument-hint: "[<ticket reference>] [new requirements]"
---

# Re-scope

Re-scope the ticket `$ARGUMENTS` names: settle its new scope, write it to the ticket, then revise the plan around the work already delivered. Run scripts as `python "${CLAUDE_PLUGIN_ROOT}/shared/sdlc.py" <verb>` (`python3` where that is the interpreter's name). The plan's format and statuses are `${CLAUDE_PLUGIN_ROOT}/shared/plan.md`, the types `${CLAUDE_PLUGIN_ROOT}/shared/types.md`, the branch rules `${CLAUDE_PLUGIN_ROOT}/shared/guard.md`, the sync `${CLAUDE_PLUGIN_ROOT}/shared/sync.md`, the grilling companion `${CLAUDE_PLUGIN_ROOT}/shared/companions.md`, and each host's pull request commands `${CLAUDE_PLUGIN_ROOT}/shared/providers/{github,ado}.md`. Terms mean what `${CLAUDE_PLUGIN_ROOT}/GLOSSARY.md` says, and why delivered work is kept is [ADR 0023](../../docs/adr/0023-a-re-scope-keeps-delivered-work.md).

## Inputs

- A ticket reference, then optionally the new requirements as text. No reference: the ticket this session has been working on, else ask which. A non-ticket input is not adopted: a re-scope needs a ticket that has a plan.
- `ship` is refused: say that a re-scope settles the developer's new requirements and writes the ticket, so it always asks, and that `/sdlc:ship <ref>` carries on from the plan once it is re-scoped. Stop.

## Steps

1. **Resolve.** `resolve <reference>`, adding `--context {namespace}[/{product}]` when the session has one. A ticket not in the store: offer `/sdlc:intake <reference>` and stop. A ticket with no plan (no `plan.md`, or a plan comment holding `No plan yet.`): say `/sdlc:plan` comes first and stop.
2. **Sync.** `sync <reference>` (with `--context`), reported as `sync.md` says, except its offer on a changed description or criteria, which this skill is answering. Keep its pull request statuses: steps 6, 9 and 11 read them.
3. **Read the ticket and the plan.** The mirror in `raw/` or the ticket file `raw/ticket.md`, criteria from their dedicated field first; the type from `ticket.json`; `plan.md` whole.
4. **Find where the new scope is.** Compare the plan with the ticket as it stands: each criterion and described behaviour no phase or Proof step covers, and each step serving scope the ticket no longer holds.
   - New requirements in the arguments or the conversation: **scope to settle**, starting from what the ticket holds now.
   - Otherwise, a gap, or a sync that just reported `description` or `acceptance_criteria`: show the gap and ask whether the ticket already holds the new scope. A yes is **scope on the ticket**: the ticket is not written for its scope. A no is scope to settle.
   - No gap and nothing new: ask what changes, then scope to settle.
5. **Scope to settle.** Run the grilling skill `companions.md` names on what changes in the deliverable and in each criterion, against the ticket as it stands; without it, one numbered list of the proposed description and criteria to confirm or correct. The result is the new description and criteria in the developer's words. Never invent a requirement: ask.
6. **A finished ticket.** When the plan lists at least one pull request and every one is merged, or the ticket is closed, ask whether to reopen it or file a follow-up ticket. Recommend reopening when the new scope changes what was delivered, and a follow-up when it is a separate deliverable beside it, saying which and why. A follow-up goes to [Follow-up](#follow-up) instead of the steps below.
7. **Write the ticket** when its scope was settled here, or a closed ticket is reopened:
   - A remote ticket: `/sdlc:submit <reference>` edit, holding the new description and criteria, and on a reopen the state, in one preview and one yes, under its revision check.
   - A local ticket: show a before and after of `raw/ticket.md`, in its `## Description` and `## Acceptance Criteria` sections, and write it after a yes. It has no state to reopen.
   - A no, a refused revision check or a failed write stops the re-scope with the plan unchanged: say what the ticket holds now.
8. **Re-check the type** against `types.md`. Propose a change only when the new scope no longer fits the recorded type, say why, and record it in `ticket.json` after a yes, keeping every other key.
9. **Build the scope delta** and confirm it once, as one table: each criterion `kept`, `changed`, `new` or `dropped`, by its number or a short label, never its text; then each phase and step `keep`, `reshape`, `remove` or `add`. The rules:
   - A `Done` step or phase is kept as written, its status and number included, even inside a phase in progress. Rework of delivered code is a new step whose body names the `Done` step it revises.
   - A `Pending` step the new scope no longer needs is removed; one it needs differently is reshaped. An `In Progress` step keeps its status, its body rewritten and its note saying what is done and what remains under the new scope.
   - `Done` and `In Progress` phases keep their numbers. Pending and new phases are numbered after the highest kept number, in the order `plan.md` sets (Code Review, Deployment and Proof last), and the table maps each renumbered phase old to new.
   - A `user-story` or `bug` gets a Proof step for each new or changed criterion, as `plan.md` says: a `Done` Proof phase stays where it is, and the new steps go in a Proof phase after every other. New behaviour with a seam is offered test-first as `${CLAUDE_PLUGIN_ROOT}/shared/tdd.md` says, in this same confirmation.
   - Per repository in the Workspace: an open pull request keeps its branch, and new steps commit to it. A merged one gets the next ticket branch: set its Worktrees row to the repository's default branch, and on a local ticket its Path to the repository's main worktree, with a one-line note naming the merged branch, so `implement`'s guard refuses it and `implement` offers the `r{N}` branch `guard.md` names.
   A correction gets a new table and a new yes. A no stops here: the ticket already holds the new scope, so say that a later `/sdlc:rescope` picks it up as scope on the ticket.
10. **Write the plan.** Apply the confirmed delta, derive the Progress rows again, and keep the statuses honest, as `plan.md` defines; the plan never restates the ticket. A local ticket's `plan.md` is edited in place. A remote ticket's is written to a scratch copy in the system temp directory and published with `plan publish <reference> --body-file <scratch copy>` (with `--context`); a refused or failed publish is reported with its error and what would clear it, and leaves the plan as it was.
11. **Back to draft.** List the open pull requests that are ready for review and whose repository the revised plan changes, and offer once to move them back to draft, so no one approves the old scope; on a yes, run the host's Back to draft command for each. Its body stays until `/sdlc:pr` rewrites it after the new work.
12. **Record it.** `/sdlc:checkpoint <reference>`, with a note naming where the new scope came from (on the ticket, or settled here), the criteria changed by label, the steps removed, added and reshaped, the phase renumbering, and any reopen, type change or move to draft.

## Follow-up

1. The new scope is what step 4 or step 5 settled. The original ticket keeps its content, plan, pull requests and state.
2. File it: a remote ticket through `/sdlc:submit` create, under the original's binding, its body the new description and criteria and a line naming the original (`Follow-up to #{n}`, or the work item's id); a local ticket by adoption, as `${CLAUDE_PLUGIN_ROOT}/shared/adoption.md` says, its description naming the original's reference. A no stops here.
3. Plan it: `/sdlc:plan <new reference>`, under its own confirmations.
4. Record it on the original: `/sdlc:checkpoint <reference>`, with a note naming the follow-up's reference and why it was split off.

## Report

The outcome first: the ticket re-scoped from the scope on it or the scope settled here, reopened, or followed up by a new ticket. Then what the ticket now holds against the plan in one line, the plan's revised Progress table, each pull request moved to draft, each repository set for an `r{N}` branch, and the next action: `/sdlc:implement <reference>` or `/sdlc:ship <reference>` for the new phases, `/sdlc:pr` once they land, and `/sdlc:prove` for the new criteria.

## Invariants

- The ticket is changed before the plan: nothing in the plan changes until the ticket holds the new scope.
- Writes only the ticket (through `/sdlc:submit` on a remote ticket, `raw/ticket.md` after a yes on a local one), the plan (`plan.md` on a local ticket, `plan publish` on a remote one), `type` in `ticket.json` after a yes, a pull request's draft state after a yes, and the journal through `/sdlc:checkpoint`; a follow-up only through `/sdlc:submit`, adoption and `/sdlc:plan`. Nothing else beyond what `sync` writes.
- Delivered work is never reopened: no `Done` step or phase changes status, body or number, and no pull request already opened or merged is closed, retargeted or merged. No status beyond those `plan.md` defines.
- Git is used for reads only: no branch, worktree, commit or push. `implement` cuts any new ticket branch.
- The new requirements are the developer's words or the ticket's; none is invented. The journal names criteria by label, and the plan never restates them.
- Never runs under the ship flag.
