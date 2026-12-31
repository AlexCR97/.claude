---
name: resume
description: Briefs a fresh session on a ticket (what the work is, where it stopped, the live state of the code and what changed upstream), ending in the single next action. Writes nothing but what its sync writes. Use when asked to resume or pick back up a ticket.
argument-hint: "[<ticket reference>]"
---

# Resume

Read the [runtime](../../shared/runtime.md) first. Resolve `{sdlc}` from this skill before using paths.

Brief a fresh session on the ticket the invocation names. Everything needed is on disk, but two things no file holds have usually moved: the code and the ticket. Sync the ticket, read it all back and print one briefing. Run scripts as `python "{sdlc}/shared/sdlc.py" <verb>` (`python3` where that is the interpreter's name). The journal is `{sdlc}/shared/journal.md`, the plan `{sdlc}/shared/plan.md`, the artifacts `{sdlc}/shared/artifacts.md`, sync `{sdlc}/shared/sync.md`; terms mean what `{sdlc}/GLOSSARY.md` says.

## Inputs

- A ticket reference. Run `resolve <reference>`, adding `--context {namespace}[/{product}]` when the session has a context.
- No reference: the ticket this session has been working on. Failing that, list the tickets in the SDLC home (`{namespace}/{product}/{source}/{id}`), the session context's product first, each with its title and the date of its latest journal entry, and ask which. Never infer the ticket from the branch name: a wrong guess briefs the session on the wrong work.
- A non-ticket input (a file, text or an idea) has nothing to resume. Say so and offer adoption by `{sdlc}/shared/adoption.md`, which asks once; the briefing then covers the new ticket, whose plan and journal do not exist yet.

## Reads

Sync first: `sync <reference>`, with `--context` as above. Its result feeds reads 3, 7 and 8.

1. **The ticket**, from the ticket directory `resolve` reports: `raw/ticket.md` for a local ticket, else the mirror `raw/raw.json` (GitHub: `issue`, `comments`, `parent`, `blocked_by`; Azure DevOps: `work_item`, `comments`, `relations`). Two or three sentences: the goal and what done looks like. Not a dump.
2. **The plan**, if there is one: the Progress table, the Workspace, and each step that is `In Progress` or `Blocked`, then the first `Pending` one. Report a stale-looking status; never correct it.
3. **The latest journal entry only**, read in full: the last file in `journal/`. Sync mirrored any posted from another machine or by another person (its `upstream.journal`): name such an entry's source as upstream, else the mirror. A failed sync leaves the entries it could not mirror unread; say so. The entry stands alone, so never read an older one, not even to look something up. No entry: say so, reconstruct where the work stopped from the plan and the code, label it a reconstruction, and recommend `/sdlc:checkpoint`.
4. **The code**: in each worktree of the plan's Workspace, git reads only (branch, HEAD, uncommitted and untracked files, stashes, commits ahead of the base branch). Compare the invocation directory and the entry's **Where** with the Workspace and say plainly when they differ: every plan target is relative to a worktree. The base branch's movement is as of the last fetch; this skill does not fetch.
5. **Artifacts** the plan cites for the in-flight or next step, and `planning/`: their `README.md` files. Never run a script under `artifacts/`, even a read-only one.
6. **Pull requests**, with the live statuses its sync read.
7. **The latest proof**, when there is one: the greatest name in `proofs/`, which sync mirrored from upstream (a remote ticket) or `proof post` kept (a local one). Its headline line, verbatim, and the link to its comment as `/sdlc:pr` builds it. When its commit (`{repository}@{short sha}` in the headline line) is not the worktree's HEAD, say it is stale: the work moved on since it was proved.
8. **Upstream**, from the sync: `upstream.status` (defined in `journal.md`, "Mirrored entry") and `upstream.fields`.
   - Nothing refreshed: nothing to say.
   - Refreshed (a `never_mirrored` ticket was mirrored now; say so): say what kind of change each field is from the refreshed mirror: title, state, labels or tags, description, acceptance criteria, new comments (author, age, a snippet), relations. A journal entry is no new comment: read 3 covers it. A new comment answering an open question of the journal is the most valuable finding. A changed description or acceptance criteria under the plan is asked about as `sync.md` says.
   - A failed sync: its error in one line; it never blocks the briefing, which then comes from the mirror as it was.

## The briefing

One message, sections in this order, any with nothing to say omitted: the ticket (reference, title, type, state, product), **The work**, **Where it stopped** (the entry's source, then its Stopped at, verbatim), **Progress**, **Code**, **Pull requests**, **Proof**, **Carried forward** (open decisions, questions and blockers of the entry), **Changed upstream**, and last **Next**, the entry's Next line verbatim. Without a journal, Next is the plan's first `In Progress`, `Blocked` or `Pending` step, labelled as inferred; without a plan, `/sdlc:plan <reference>`. Exactly one next action closes the briefing.

When the session has no context, adopt the ticket's namespace and product for the session: open the briefing with `Session context: {namespace}/{product} (adopted from {reference})` and pass `--context` on every later call. This lives in the conversation only. A context that is set is never replaced; where the ticket is outside it, say so.

## Invariants

- Writes nothing but what sync writes (the mirror, and a pull request it adds to the plan): no code, no entry, no plan edit of its own. The one other exception is an adoption the user confirmed. Starts nothing: no plan, no implementation.
- Git, `gh` and `az` are used to read. Never commit, stash, fetch, check out or push.
- Label every reconstruction; never present an inference as a record.
- The ticket's content comes from the mirror or `raw/ticket.md`, never from a derived summary.
