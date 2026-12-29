# Journal

The format of a ticket's journal (`journal/`), of a journal entry posted upstream, and of the pull request statuses `sync` reports ([`sync.md`](sync.md)). `checkpoint` writes a local ticket's entries and posts a remote ticket's; `fetch` alone writes a remote ticket's `journal/`, as its mirror; `resume` reads the latest entry. Terms are in [`GLOSSARY.md`](../GLOSSARY.md).

## Entry file

- **Name:** `journal/{YYYY-MM-DD}T{HH-MM-SS}Z.md`, the UTC time the entry is written, with `-` where a clock has `:`. The names sort in time order. Read the clock in UTC (`date -u +%Y-%m-%dT%H-%M-%SZ`, or `(Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH-mm-ssZ")`).
- **Created once, never edited or deleted.** Before writing or posting, confirm the name is free in `journal/` and, on a remote ticket, among the entries upstream; when it is taken, use the next free second. A correction is a new entry that says what it corrects.
- **The latest entry stands alone.** It carries forward every question and blocker still open from the previous one. An item is dropped only when this session resolved it, and the entry says how under Decisions.
- **No ticket location inside an entry.** The directory is the record of where a ticket is filed, and a stored location goes stale. A reference to another ticket is short within this ticket's product and qualified across products.

## Entry

An entry is about 250 words: what a later session needs to pick the work up, and nothing it can read for itself from git, the plan or the ticket. Each line is one fact, written once.

````markdown
# Journal entry - {YYYY-MM-DD HH:MM} UTC

**Where:** `{repository}` @ `{branch}`, HEAD `{sha}` ({subject}){, base `{base branch}`}

**Worktree state:** {N modified, N untracked, uncommitted}

**Stopped at:** {the step} - {its honest state, in at most two sentences}

**Next:** {the single next action, in one sentence}

**Ship run:** {end point}

### Done

- {one outcome, in one line}

### Decisions

- **{what was decided}** - {why, over what}{; cost if wrong: {what breaks or must be redone}}
- **{what was assumed}** (assumed) - {its basis}{; cost if wrong: ...}

### Open questions

- {the question, and who or what can answer it}

### Blockers

- {the blocker, and what would clear it}
````

- **The title** is the UTC time the entry is written, to the minute. It names neither the ticket, which the entry's directory or comment already belongs to, nor the step, which Stopped at opens with.
- **Stopped at opens with the step**: `Phase N, Step N.M`, or `Planning`, `Refinement` or `Review`.
- **Where, Stopped at and Next are always present.** Where names the repository by name and the base only when it is not the default branch. Outside a repository, `**Where:** not in a repository`. When the work spans several worktrees, write one Where, and one Worktree state when it applies, per worktree.
- **Worktree state is present only when the worktree is not clean**: uncommitted or untracked files.
- **Next is specific enough to start on without re-reading anything**: a file and an action, never a bare "Continue Phase 2". When nothing is pending: `Nothing pending; all phases complete. Awaiting review.`
- **The Ship run line is in an entry a ship run wrote, and only there**, naming the run's end point: `checkpoint` writes it under the ship flag. `pr` reads every entry so marked, whichever run wrote it, for the decisions a reviewer must weigh and the commands run, so a resumed run keeps the first run's.
- **Done holds at most five outcomes**, each one line: what changed, never an attempt or what the session merely observed.
- **A decision is one line**: what was decided in bold, then why. Under the ship flag it ends with its cost if wrong, as [Ship runs](conventions.md#ship-runs) says; elsewhere the cost is optional. What the plan left unspecified and the session assumed is a decision marked `(assumed)`, its basis as the why. A decision copied from the plan's Decisions (`plan.md`) keeps its wording, less its `Affects` clause.
- **Decisions stated earlier in the session**, such as an `implement` run's report, are carried over: that report is their only record. Every decision reaches the entry, so an entry with many runs past the budget there and nowhere else.
- **No Proof section.** A proof is posted as its own comment ([`proofs.md`](proofs.md#the-proof-comment), [ADR 0022](../docs/adr/0022-a-proof-is-its-own-comment.md)), never copied into an entry.
- **Open questions and Blockers are one line each.**
- **Omit an empty Done, Decisions, Open questions or Blockers section.**
- **This shape is for new entries.** An earlier entry, and the comment that posted it, keep the shape they were written in: a title linking the ticket, then a `## {time} UTC - {step}` line. A reader takes that line's step as where it stopped, and its Inferences section as assumed decisions. An earlier entry's `### Proof` table is the proof of its day, read as it stands.

An entry in this shape:

````markdown
# Journal entry - 2026-11-25 17:15 UTC

**Where:** `ledger` @ `feat/1234-cache-ledger`, HEAD `8b6f2655` (feat(ledger): cache account lookups)

**Worktree state:** 2 modified, 1 untracked, uncommitted

**Stopped at:** Phase 2, Step 2.1 - the eviction test is written and fails as expected; the eviction itself is half-done in `LedgerCache.cs`.

**Next:** Make `LedgerCacheTests.Evicts_after_ttl` pass by evicting expired entries in `LedgerCache.Get`.

**Ship run:** pr

### Done

- Phase 1 committed: the cache interface and its in-memory implementation.
- Wrote the failing eviction test for Step 2.1.

### Decisions

- **Cache per account, not per query** - every query reads one account, and per-query keys would duplicate entries; cost if wrong: the cache keys and their tests are redone.
- **A five-minute TTL** (assumed) - the ticket names no lifetime, and balances settle within minutes; cost if wrong: one constant changes.

### Open questions

- Should a balance change evict at once? The product owner can answer.
````

## Posted entry

A remote ticket's journal lives upstream: `checkpoint` posts every new entry as one comment on the GitHub issue or Azure DevOps work item with `python "${CLAUDE_PLUGIN_ROOT}/shared/sdlc.py" journal post <ref> --body-file <path>` (adding `--context` when the session has one), and writes no file of its own. The verb posts the plan comment first when the ticket has none ([`plan.md`](plan.md) "Upstream"), then the entry, then mirrors the journal into `journal/` as upstream holds it ([Mirrored entry](#mirrored-entry)). A local ticket's entries are files on disk only. The journal and the plan go upstream; artifacts stay local, as a session cache ([`artifacts.md`](artifacts.md)), but for a proof's comment and its images, which `proof post` posts ([`proofs.md`](proofs.md#the-record)). A diagnosis is a comment of its own too, posted by `diagnosis post` ([`diagnoses.md`](diagnoses.md#the-record)).

````markdown
sdlc-journal-entry `2026-11-23T14-05-09Z.md`

# Journal entry - 2026-11-23 14:05 UTC
...
````

- **Marker.** The comment's first line is exactly `` sdlc-journal-entry `{entry file name}` ``, the name the entry takes in `journal/`. It matches ``^sdlc-journal-entry `(\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}Z\.md)`$``, and the capture is the file name. A comment whose first line does not match is not a journal entry, whatever else it says. The backticks keep a renderer from linking the name as a `.md` domain.
- **Posted form.** The marker line, one blank line, then the entry verbatim: the full entry, never a summary. Both sources take Markdown, and `journal post` posts it as such; its provider notes (`providers/github.md`, `providers/ado.md`) say how.
- **Posted once, never edited or deleted**, like the file. A correction is a new entry, posted as its own comment.
- **A failed post is not kept.** `checkpoint` warns that the entry was not posted, with the error, and does nothing else: no file, no backlog, no retry. A checkpoint runs only where the ticket was just synced, so a failed post is rare, and losing its entry is an accepted risk ([ADR 0017](../docs/adr/0017-a-remote-tickets-journal-is-written-only-by-its-mirror.md)).
- **A failed read-back loses nothing.** When the post landed but the mirror read after it failed, the entry is upstream, and the next sync mirrors it.
- **Not backfilled.** Entries written before a ticket's journal was posted stay in `journal/`; the next entry carries forward what is open.

## Mirrored entry

A remote ticket's `journal/` is part of its mirror, and only `fetch` writes it. `fetch`, run by `intake` and `sync`, and `fetch --journal`, run by `journal post` after its post, write each marked comment upstream as the file its marker names, holding the entry as posted: the comment after the marker line and the blank line. A file already in `journal/` is never overwritten, so a mirror only gains entries. Its report's `fetched.journal` lists the names `written` and those `kept`; `fetch --journal` reports the same as `journal`, and writes nothing else: `raw/` and `ticket.json` stay as they were.

- **Read tolerantly.** Whitespace, a BOM and CRLF around the marker line do not hide it. A name posted twice counts once, as first posted.
- **The latest entry** is the greatest name among `journal/` and the entries upstream: names sort in time order on every machine. An entry another machine posted is upstream only until the next sync.
- **`fetch --check`** adds, for a remote ticket it reached upstream:
  - `journal`: `upstream`, every entry's name, oldest first; `unmirrored`, those `journal/` lacks; and while any is unmirrored, `newest_unmirrored`, `{name, entry, author}`, the newest of them in full. With `changed` it reads the live comments, otherwise the mirror's.
  - `status`, the one value a skill acts on. Every post moves the revision, so after a checkpoint `changed` is true and `status` says whether that is all it was:
    - `unchanged`: the revision has not moved, and `journal/` holds every entry upstream.
    - `journal_only`: nothing but sdlc's own comments, journal entries, proof comments and diagnosis comments, differs from the mirror, every one of them already in `journal/`, `proofs/` and `diagnoses/` (this machine's own posts).
    - `journal_unmirrored`: nothing but sdlc's own comments differs from the mirror, and `journal.unmirrored` lists entries `journal/` lacks, `proofs.unmirrored` proof comments `proofs/` lacks ([`proofs.md`](proofs.md#the-proof-comment)), or `diagnoses.unmirrored` diagnosis comments `diagnoses/` lacks ([`diagnoses.md`](diagnoses.md#the-diagnosis-comment)). A sync mirrors all three.
    - `plan_changed`: nothing but sdlc's own comments differs, and the plan comment is among them: it was edited, or first posted, elsewhere. `sync` refreshes `plan.md`; `plan publish` refuses until it has.
    - `changed`: something besides journal entries and the plan comment differs.
    - `never_mirrored`, `stale_mirror` and `local` are answered before upstream is asked, as the provider notes say.

## Pull request status

`sync` reports one line per pull request that delivers the ticket, read live and never stored; the plan's `## Pull requests` section lists their URLs ([`plan.md`](plan.md)).

- **The label** is `{owner}/{repository}#{number}` for GitHub and `{project}/{repository}!{number}` for Azure DevOps.
- **The status** is the host's own: `draft`, `open`, `merged` or `closed`, then optionally the checks (`checks passing`, `checks failing`, `checks pending`) and the review state (`approved`, `changes requested`, `waiting for author`, `rejected`), comma-separated.
- **A pull request that delivers two tickets is in both plans**; a plan knows nothing of another ticket.
- **A pull request belongs to the ticket** when it was opened for it in the session, the user said so, its head is a branch the plan's Workspace section lists, or the ticket links it natively. A branch whose name resembles the ticket is never enough.
