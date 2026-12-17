# A re-scope keeps delivered work

New requirements can arrive after a ticket's plan has been written and implemented, sometimes after its pull request is open or merged, and reshape its deliverable and acceptance criteria. `/sdlc:plan`'s re-run only corrects step statuses, so `/sdlc:rescope` re-scopes a ticket whose plan exists. It rests on four decisions.

- **The ticket changes first.** The new scope reaches the ticket before the plan changes: a remote ticket through `/sdlc:submit`, a local ticket's ticket file after a preview. Plans never restate the ticket ([ADR 0004](./0004-ticket-content-is-never-copied-into-a-derived-document.md)), so a plan revised ahead of its ticket would leave `resume`, `prove` and `pr` reading the old criteria. A declined write stops the re-scope with nothing replanned. Where the ticket was already re-scoped upstream, the developer confirms that what it now holds is the new scope, and nothing is written to it.
- **Delivered work is never reopened.** A `Done` step or phase stays `Done`, even inside a phase still in progress, and so do its phase number and the pull requests already opened or merged. Rework of delivered code is a new step naming the `Done` step it revises. A `Pending` step the new scope no longer needs is deleted, and the journal says so; an `In Progress` step keeps its status, its body and note rewritten. Only pending and new phases are renumbered, so the journal's and the commits' phase numbers stay true.
- **A merged pull request is never reused.** A repository whose pull request merged gets a new ticket branch, `{prefix}/{id}-r{N}-{title-slug}` ([`guard.md`](../../shared/guard.md)); one whose pull request is open keeps its branch and takes new commits.
- **A finished ticket is reopened or followed up, asked each time.** When every pull request is merged or the ticket is closed, the developer chooses. Reopening is recommended when the new scope changes what was delivered, and a follow-up ticket when it is a separate deliverable beside it. A follow-up is filed and planned as a new ticket; the original keeps its plan and gains only a journal entry naming it.

We rejected a fifth step status such as `Dropped`, because every skill that reads statuses would have to learn it for a case a deletion and a journal line cover. We rejected always filing a follow-up, because most late requirements change the delivered thing, and splitting them leaves one ticket's criteria describing work a second ticket undid. We rejected always reopening, because a separate deliverable is its own ticket, and reopening rewrites a finished ticket's record of what shipped.

The costs:

- A deleted `Pending` step is found only in the journal entry that names it.
- Reopening changes the upstream ticket's state, a write the developer approves in the same preview as the new criteria.
- A re-scope is always interactive: the new requirements are the developer's to settle, so a ship run cannot re-scope, only carry on from a plan already re-scoped.
