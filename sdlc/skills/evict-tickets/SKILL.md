---
name: evict-tickets
description: Deletes the local copy of delivered remote tickets (closed upstream, with no pull request still open) from the SDLC home, and optionally their worktrees and merged branches, after listing them for one confirmation. Use when asked to evict, clean up, prune or free the local copies of finished tickets.
argument-hint: "[<namespace> | <namespace>/<product> | <ticket reference>]"
---

# Evict tickets

Read the [runtime](../../shared/runtime.md) first. Resolve `{sdlc}` from this skill before using paths.

Evict the delivered remote tickets in what the invocation names: delete each one's ticket directory, a cache `fetch` rebuilds, and, on a separate yes, the worktrees and branches its work no longer needs. Run scripts as `python "{sdlc}/shared/sdlc.py" <verb>` (`python3` where that is the interpreter's name). Terms mean what `{sdlc}/GLOSSARY.md` says; the decision is [ADR 0023](../../docs/adr/0023-delivered-remote-tickets-are-evicted.md).

## Inputs

- **The scope**: nothing for the whole SDLC home, a namespace, `{namespace}/{product}`, or a ticket reference, read as `/sdlc:export` reads it. Pass it through as written.
- Add `--context {namespace}[/{product}]` when the session has a context, so a short ticket reference means the nearest ticket.
- `ship`: the [ship flag](../../shared/conventions.md#ship-runs). A ship run never evicts: it lists, reports, and stops there.

## List

`evict [<scope>] [--context ...]`. It writes nothing and prints JSON:

- `delivered`: each ticket closed upstream (a GitHub issue closed for any reason, an Azure DevOps state whose category is `Completed` or `Removed`) with no pull request open, a draft or on an unknown host, with its `reason`.
- `gone`: each ticket upstream no longer has: its repository or project reads, and the ticket answers not found.
- `held_back`: each delivered ticket that should stay, with why: its directory holds what upstream lacks (a `plan.md` edited by hand or never published, or a journal entry, proof or diagnosis posted elsewhere and not mirrored here), or its plan has numbered phases not `[x] Done`, each named with its status (the Prerequisites row is not counted). Kept unless the user names it.
- `skipped`: each ticket whose state or pull requests could not be read (a sign-in, the network, an account that cannot see the repository, a pull request on an unknown host, a mirror never fetched), with the error. Kept.
- On every listed ticket, `worktrees`: each worktree its plan names on this machine, whether it is `removable` and why, and whether its branch is `branch_deletable`.
- `digest`: what `--apply` takes back.

Exit 3: the scope is ambiguous; show the candidates and ask which. Exit 1: report the error and its hint; nothing was written.

## Confirm

Show one message: the delivered and gone tickets (the batch), then the held-back ones with their reasons, the skipped ones with their errors, and each listed worktree with its reason and branch. Nothing listed: say so and stop.

1. **The batch**: ask for one yes to evict the delivered and gone tickets. Anything else is a no: evict nothing.
2. **Held-back tickets**: evicted only when the user names them, each by its qualified reference.
3. **Worktrees and branches**: a separate yes, asked only when a removable worktree is listed: it removes each removable worktree of the evicted tickets, and deletes its local branch when `branch_deletable`.

Under `ship`, ask nothing and evict nothing: report the listing and that `/sdlc:evict-tickets` evicts it.

## Evict

`evict [<scope>] --apply --digest <digest> [--include <ticket>]... [--worktrees] [--context ...]`. It prints the listing again with `evicted`, `worktrees_removed` and `branches_deleted`.

- Exit 1 with "the batch changed since it was listed": a ticket's state moved between the listing and the yes. Nothing was evicted: list again and ask again.
- Exit 1 with "--include names no held-back ticket": a named ticket is not held back in the listing as it stands now. Nothing was evicted: list again and ask again.

## Report

One short message: the tickets evicted, the worktrees removed and the branches deleted, then what was kept and why (held back, skipped, not removable). Say that a remote ticket comes back with `/sdlc:intake <reference>`.

## Invariants

- Never lists or evicts a local ticket: its directory is its only home.
- Never writes upstream, and never deletes a remote branch.
- Deletes nothing before an explicit yes to the batch shown, and nothing beyond it: a ticket's state that moved since the listing refuses the whole batch.
- A worktree with uncommitted changes or unpushed commits, and a branch whose pull request did not merge, are kept.
