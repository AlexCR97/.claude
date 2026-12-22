# Sync

How a skill keeps a ticket's mirror current and reads the status of the pull requests that deliver it, so neither waits for `/sdlc:intake` or `/sdlc:checkpoint`. `resume`, `plan`, `implement`, `checkpoint`, `pr` and `deploy` sync at their start, `commit` after it pushes, and `submit` when its revision check finds the mirror behind an edit. Terms are in [`GLOSSARY.md`](../GLOSSARY.md); the plan's `## Pull requests` section is in [`plan.md`](plan.md).

## The verb

`python "${CLAUDE_PLUGIN_ROOT}/shared/sdlc.py" sync <reference> [--pull <url> ...]`, adding `--context {namespace}[/{product}]` when the session has one. It asks nothing, under the ship flag or not: it writes the local mirror, and the plan's `## Pull requests` section when it finds a pull request the section lacks.

1. Before upstream is asked, a remote ticket's `plan.md` is written anew from the plan comment the mirror holds, so a mirror from before the warning gains it and a deleted one comes back, offline too ([`plan.md`](plan.md) "Upstream"). A `plan.md` edited by hand is kept, never overwritten; after a refresh it is judged again.
2. `fetch --check`; when anything besides this machine's own journal posts changed (any `status` but `unchanged`, `journal_only` and `local`), the mirror is refreshed as `fetch` refreshes it, journal entries and `plan.md` included.
3. The pull requests that deliver the ticket are gathered: the URLs the plan's `## Pull requests` section lists; those whose head is a branch in the Worktrees table of the plan's Workspace, on GitHub or Azure Repos by the `origin` of the row's path, or, when the row has no path on this machine, of the ticket worktree `guard.md` names under `worktree_root`, else of a clone named after its repository directly under the product's `scan_roots` (a protected branch, a repository with no clone here and another host are skipped); those the ticket links natively (an Azure DevOps `ArtifactLink` relation, a GitHub pull request linked to close the issue, never one that only mentions it); and each `--pull` URL, which is how a pull request opened or named in the session is added.
4. Every status is read live, together; none is stored. A pull request the section does not list yet is added to it: through the plan comment, as `plan publish` writes it, when the plan is published, added to the plan the mirror holds rather than to `plan.md`, so a hand edit of `plan.md` never goes up with it; in `plan.md` itself when it is not (a local ticket, or a remote one before the one-off migration publishes its plan).

It prints:

```json
{
  "ref": "github:1234",
  "ticket_dir": "...",
  "changed": true,
  "upstream": {
    "status": "changed",
    "refreshed": true,
    "fields": ["description", "acceptance_criteria"],
    "journal": ["2026-11-25T10-00-00Z.md"]
  },
  "pulls": {
    "changed": true,
    "lines": [{ "label": "acme/billing-app#12", "url": "https://github.com/acme/billing-app/pull/12", "status": "open, checks passing" }],
    "skipped": [{ "path": "...", "branch": "main", "reason": "a protected branch heads no pull request of a ticket" }]
  },
  "plan": "mirrored",
  "delivered": false,
  "delivered_reason": "acme/billing-app#12 is still open"
}
```

- **`changed`** is true when the mirror was refreshed or a pull request was added to the plan's section.
- **`pulls.lines`** holds every pull request, the section's first, each with its live status; a URL the section lists that no host recognises is reported as `not on GitHub or Azure Repos`.
- **`upstream.status`** is `fetch --check`'s ([`journal.md`](journal.md) "Mirrored entry"), `plan_changed` when the plan comment was edited elsewhere; `local` for a local ticket.
- **`upstream.fields`** names what the refresh changed, in the ticket's terms: `title`, `state`, `description`, `acceptance_criteria`, `comments` (journal entries and the plan comment left out), and `labels`, `parent`, `sub_issues`, `blocked_by`, `blocking` on GitHub, `tags`, `relations` and any other field by its reference name (`System.AssignedTo`) on Azure DevOps. GitHub's criteria are the body's `Acceptance Criteria` section; a bug's reproduction steps count as its description. Empty for a mirror refreshed from none.
- **`upstream.journal`** names the entries the refresh mirrored: posted from another machine or by another person.
- **`delivered`** is true when the ticket's work is delivered: final upstream, as the mirror now holds it (a GitHub issue closed for any reason, an Azure DevOps state whose category is `Completed` or `Removed`), with no pull request in `pulls.lines` open, a draft or on an unknown host. A local ticket, and a state that could not be judged, are never delivered. **`delivered_reason`** says why, in one line.
- **`plan`** is `mirrored` when `plan.md` holds the plan comment, `edited_locally` when it was edited by hand and kept, and `none` when there is no plan comment to mirror (a local ticket, or a remote one whose plan is not published). `fetch` reports the same as `fetched.plan`.

## Reporting

- **Nothing changed** (`changed` false): say nothing.
- **Something changed**: one line naming the fields, the journal entries, a plan edited elsewhere and the pull requests added. It stops nothing, with one exception:
- **`description` or `acceptance_criteria` changed under an existing `plan.md`**: the plan may no longer fit the ticket. Name the fields and ask whether to re-scope the ticket through `/sdlc:rescope` or carry on. Under the ship flag, carry on: state it as an `(assumed)` decision (the fields that changed, and that the run kept the plan), so `checkpoint` records it, and `pr` names the change in a Pre-merge line of the pull request body.
- **`plan: edited_locally`**, from `sync`, or as `fetched.plan` from `fetch` (`intake`) or `plan publish`: say in one line that the ticket's `plan.md` was edited by hand, kept, and not published. Then ask once, with two options. **Drop the local edits**: delete `plan.md` and run `sync`, which writes it anew from the mirror. **Push them upstream**: `plan publish <reference> --body-file <the ticket's plan.md>`, which drops the warning on the way. Until one is chosen, publish no other change to the plan: a scratch copy of `plan.md` would carry the edit up unreviewed. A publish refused with `plan_changed` (the plan upstream was edited too since the mirror) is reported, and the edits stay: the developer drops them, or folds in the upstream change by hand and pushes again; nothing is merged for them. Under the ship flag this is a hard stop ([Ship runs](conventions.md#ship-runs)).
- **`delivered` true**: as the skill's last step, after its own report, offer in one line to evict the ticket's local copy with `/sdlc:evict-tickets <reference>`, and run it only on a yes, which then confirms the eviction itself. Under the ship flag, offer nothing and evict nothing: say the ticket can be evicted, so the run's report names it.
- **A failure** (signed out, offline, refused) exits non-zero with its error. Report the error in one line and carry on: a failed sync never blocks the skill. The mirror and the plan stay as they were.
