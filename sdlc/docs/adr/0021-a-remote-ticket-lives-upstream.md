# A remote ticket lives upstream

This supersedes the clause of [ADR 0009](./0009-a-remote-tickets-journal-lives-upstream.md) that keeps the plan, the pull request record and the artifacts local and carries them between machines in an archive. For a GitHub issue or an Azure DevOps work item, the tracker is now authoritative for everything sdlc keeps about the ticket. The SDLC home is a cache any machine can rebuild with `fetch`. Both sources work the same way. Local tickets are unchanged, and nothing turns this off.

- **The plan is one comment.** Its first line is the marker `sdlc-plan`, and the plan's Markdown follows verbatim. That Markdown is both what a colleague reads on the ticket and what `fetch` parses. sdlc posts it before any of its other comments: `plan` posts it, or the first `journal post` posts it holding the local plan or the placeholder `No plan yet.` It is pinned on GitHub when the account can pin. Azure DevOps cannot pin. The description is never touched and holds no pointer to the plan.
- **Edits go through the mirror.** Every change, a step status included, is published with `plan publish` and then fetched back. `fetch` is the only writer of a remote ticket's `plan.md`, as it already is of `journal/` ([ADR 0017](./0017-a-remote-tickets-journal-is-written-only-by-its-mirror.md)). `plan publish` refuses to write over a ticket that changed upstream, or over a plan edited elsewhere (`plan_changed`), since the mirror was taken. A failed publish stops `implement`, so the plan upstream never falls behind the work. Upstream writes go through `sdlc.py` (`plan publish`, `journal post`), not through recipes in the skills.
- **No machine's paths go upstream.** The Workspace names each worktree by repository and branch. Each machine finds it under its own `scan_roots` or `worktree_root`.
- **`pulls.md` is gone.** The plan's `## Pull requests` section lists URLs only, and `sync` reads their statuses live. It finds them by head branch, by `--pull`, and by the tracker's own links: an Azure DevOps `ArtifactLink`, or a GitHub pull request linked to close the issue.
- **Artifacts are a session cache.** They stay on the machine that made them. What must outlast a session goes into the journal entry or the plan.
- **An archive carries a remote ticket as its `ticket.json` alone,** stripped of its revision, so the importing machine fetches everything else anew. The archive's mirror-revision merge is gone with it.
- **Existing tickets move once,** through a migration script that a developer runs by hand: a dry run by default, `--apply` to write. No skill migrates anything.

We rejected putting the plan in the description, because a description is the ticket's content, other people edit it, and the revision check would treat every status change as an edit to the ticket. We rejected one sub-issue or child Task per phase, because it fills the board with sdlc's internals and takes many writes to move one status. We considered a child Task holding the whole plan on Azure DevOps, which spares the ticket's followers a notification on every edit. We kept the comment on both sources: one shape, one code path, and the notifications are accepted (2026-12-16). We rejected publishing a local working copy at checkpoints, because two machines could then disagree about which plan is current, the problem 0009 solved for the journal. We rejected tracker attachments for artifacts, because neither source can edit an attachment in place, and what a reader needs from an artifact fits inline.

The costs:

- Every status change is a write on the ticket. On Azure DevOps that is a revision and most likely a notification to each follower.
- A colleague's edit to the plan comment is honoured, and the next publish waits for a sync.
- A plan longer than 65,536 characters cannot be published on GitHub.
- Working on a remote ticket needs the network, which Claude Code needs anyway.
