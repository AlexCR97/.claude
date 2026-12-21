# Delivered remote tickets are evicted

A remote ticket's directory stayed in the SDLC home for good once its work was delivered. Since [ADR 0021](./0021-a-remote-ticket-lives-upstream.md), everything in it but this machine's session artifacts is a cache that `fetch` rebuilds. So the home filled with tickets nobody would open again, and the ticket worktrees their plans named stayed checked out beside them.

A delivered remote ticket is now evicted: its whole directory is deleted, and on a separate yes, so are its worktrees and merged branches.

- **Delivered** means final upstream and nothing left to merge. A GitHub issue is final when it is closed, for any reason. An Azure DevOps work item is final when its state's category is `Completed` or `Removed`. Nothing to merge means no pull request is open, a draft, or on a host whose state cannot be read. The state is read live, never taken from the mirror alone. `sync` reports the verdict, `evict` acts on it, and both use one function.
- **Remote tickets only.** A local ticket's directory is its only home, so it is never listed, even when named.
- **The whole directory goes,** `artifacts/` included, plus the `{source}` directory once it is empty. Product and namespace directories stay, since they hold configuration.
- **One yes for the batch shown.** `evict` lists first and writes nothing. `--apply` takes back the listing's digest and refuses a batch whose state moved since.
  - A ticket that upstream no longer has is listed as gone and evicted with the batch. Not found counts as gone only while the ticket's repository or project still reads, since GitHub answers not found for a repository the account cannot see.
  - A ticket whose state or pull requests could not be read is skipped and reported.
  - A ticket whose directory holds what upstream lacks is held back unless named: a `plan.md` edited by hand or never published, or a journal entry not mirrored.
  - So is a ticket whose plan comment has a numbered phase not `[x] Done`: closed upstream with work still planned is as often abandoned as finished elsewhere, and the developer decides which. The Prerequisites row does not count, since it is often never ticked on delivered work.
- **Worktrees and branches take their own yes.** A worktree is removed only when it is a linked worktree, clean, and fully pushed. A local branch is deleted only when a pull request it heads merged. A remote branch is never deleted.
- **Offered, never automatic.** Every skill that syncs a delivered ticket offers `/sdlc:evict-tickets` as its last step. A ship run only reports that the ticket can go.
- **No record is kept** of what was evicted. `/sdlc:intake <reference>` brings a ticket back.

We rejected evicting on `sync` without asking, because a hand-edited plan or an unpushed worktree is lost for good. We rejected keeping `artifacts/` behind: it is a session cache, and a partial directory looks like a ticket that is still in the home. We rejected a closed state alone as the test, because a fix that is closed with its pull request still in review has not landed.

The costs:

- Listing reads every remote ticket in scope upstream, one call each, plus its pull requests.
- On Azure DevOps each verdict also reads the work item type's states, to learn the category.
- Scouts and captures under `artifacts/` are gone with the ticket. Whatever matters from them belongs in the journal or the plan first.
