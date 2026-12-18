# A proof is its own comment

A proof used to reach the ticket only as the `### Proof` table of the next journal entry. A reviewer had to dig through a session log to learn whether the work was proved, and saw none of what was observed: the screenshots stayed under `artifacts/proofs/`, which [ADR 0021](./0021-a-remote-ticket-lives-upstream.md) keeps on the machine that made them.

Each `/sdlc:prove` run now posts its proof as one comment on the ticket, written for a reviewer who wants to read and see the result fast.

- **One comment per run, posted once.** Its first line is the marker ``sdlc-proof `{YYYY-MM-DDTHH-MM-SSZ}` ``, the time the proof started. It is never edited or deleted. A rerun posts a new comment, and a failed or inconclusive run is posted too. `fetch` mirrors it into the ticket's `proofs/`, and leaves it out of the content that decides whether the ticket changed.
- **Key points only.** The comment opens with a headline line of verdict counts, environment and commit. Then comes one block per claim, proved first and disproved last, each with a callout saying what to look at and one piece of evidence. The details are kept for last.
- **Images only where they are key, and they go up with the comment.** This is the one exception to ADR 0021's rule that artifacts stay local. On GitHub `gh issue comment --attach` uploads them, as pasting into the web UI does; it needs `gh` 2.99 or later. On Azure DevOps each image goes through the work item Attachments API and is shown inline by its URL, with no relation added. Below `gh` 2.99, or when an upload is refused, the comment goes up as text and names each image left out.
- **Production proofs post text only,** since a production result is never saved.
- **The journal entry drops its Proof section.** Entries already written keep theirs.
- **Writes go through `sdlc.py proof post`,** as the plan and the journal go through `plan publish` and `journal post`. A local ticket keeps the same body in `proofs/{time}.md`. A pull request with no ticket gets it as a pull request comment.

We rejected keeping the proof in the journal entry, because a reviewer reads the ticket and not the session log. We rejected a branch of images per ticket, embedded by relative `blob` links. It works for private repositories, but it leaves branches to purge, and a purge breaks every old comment's images. We rejected a gist, because a gist's access is not the repository's.

The costs:

- Every proof run is one more comment, and on Azure DevOps one more revision and notification.
- A machine with `gh` older than 2.99 posts proofs without images.
- Uploaded images are never cleaned up; they live as long as the comment.
- Microsoft does not document `<details>` in work item comments, so on Azure DevOps the details sit under a plain heading until a test comment shows otherwise.
