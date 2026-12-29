# Plan

The format of `plan.md`, the file in a ticket directory that holds the phased plan, and the step status vocabulary every skill that reads or writes it uses. Written by `plan`; its statuses are kept honest by `implement` and `checkpoint`. A remote ticket's plan lives upstream ([Upstream](#upstream)). The types that shape its phases are in [`types.md`](./types.md).

## Template

````markdown
# Implementation Plan - [{reference}: {title}]({url or raw/ticket.md})

> Generated on {date} UTC. Source of truth: {the mirror in raw/, or raw/ticket.md}
> Session history: [journal/](journal/)

## Progress

| Phase                           | Activity   | Status      |
| ------------------------------- | ---------- | ----------- |
| [Prerequisites](#prerequisites) | -          | [ ] Pending |
| [Phase 1: {name}](#{anchor})    | {activity} | [ ] Pending |

## Workspace

### Scan roots

- `{absolute directory}` - {default scan root | given by the user | invocation directory | found by search}

### Worktrees

| Repository | Branch | Kind          | Path                   |
| ---------- | ------ | ------------- | ---------------------- |
| {name}     | {name} | main / linked | `{absolute directory}` |

(A remote ticket's plan drops the Path column and the Scan roots and Plain directories tables: [Upstream](#upstream).)

### Plain directories

| Plain directory | Path                   |
| --------------- | ---------------------- |
| {name}          | `{absolute directory}` |

### Projects

| Project | Lives in                                           | Path                   | Technology   |
| ------- | -------------------------------------------------- | ---------------------- | ------------ |
| {name}  | {repository, repository@branch or plain directory} | {relative to Lives in} | {technology} |

## Pull requests

- {URL of a pull request that delivers this ticket}

## Decisions

- **{what was decided}** - {why, and what it was chosen over}; cost if wrong: {what breaks or must be redone}. Affects {Workspace, or the phase or step}.

## Prerequisites

- [ ] {something that must be true before any phase starts}

## Phase 1: {name}

**Scope:** {one sentence}

**Activity:** {one of TDD, Development, Testing, Design, Deployment, Documentation, Code Review, Human Review, Proof}

**Projects touched:** {projects}

### Step 1.1

**Status:** Pending

**Target:** `{path relative to its project's worktree}`

**Artifacts:** -

{what to do and why, specific enough to act on}

### TDD phase additions

**Seams:** confirmed by the user on {date}, or decided by a ship run on {date} (a TDD phase only)

- `{public interface}` - {what testing there catches and misses}

**Not TDD:** {a Development or Testing phase over code with behaviour: why it is not test-first}

### Step 2.1 (a slice in a TDD phase)

**Status:** Pending

**Target:** `{test path}`, then `{production path}`

**Seam:** `{one of the phase's confirmed seams}`

**Artifacts:** -

{the behaviour the test asserts, as a specification, and where its expected value comes from}
````

## Rules

- **The header links the ticket**: its URL for a remote ticket, `raw/ticket.md` for a local one. A plan never restates the ticket's content, only what the work needs from it.
- **The Workspace section lists only what the plan works in** (see `conventions.md`). Its paths are absolute; the Projects table's path is relative to the worktree or plain directory in its `Lives in` column. Omit a table with no rows. A remote ticket's plan holds no absolute path ([Upstream](#upstream)).
- **Pull requests** lists the URL of each pull request that delivers the ticket, one `- {url}` line each, or `None yet.` when there is none. Only URLs: `sync` reads their statuses live, and adds a pull request it finds that the section lacks ([`sync.md`](sync.md)).
- **Decisions** is written only by `plan` under the [ship flag](conventions.md#ship-runs): one line per decision it made in place of a question (the workspace, the seams, a test-setup phase, an assumption the plan's shape rests on), which `checkpoint` carries into the journal. Omitted otherwise.
- **Prerequisites** is omitted when empty.
- **A phase** has one Activity and one scope sentence.
- **A step** names one target: a path relative to its project's worktree, with `in {repository@branch}` added when the workspace holds more than one worktree of that repository. A step with no file target, such as one that answers a question, names what it produces instead.
- **A TDD phase** (see [`tdd.md`](./tdd.md)) records the seams the user confirmed in its `**Seams:**` list, and none is planned before that confirmation; under a ship run, the seams the run decided, each also in Decisions. Each of its steps is one slice: its `**Target:**` names two paths, the test then the production code, and its `**Seam:**` names one confirmed seam. A phase over behaviour that is not TDD says why on its `**Not TDD:**` line; configuration, documentation, spikes and infrastructure need none.
- **A Code Review phase** is planned only under a [ship run](conventions.md#ship-runs), when the companion's code review is installed ([`companions.md`](./companions.md)) and an earlier phase changes code; outside one, when to review is the developer's call. Without the companion, the plan says so and gives the install command once, as `companions.md` says. It has two steps. **Review** runs the companion's code review on the ticket branch against its target, with the mirror and the plan as the spec; its target is the findings, `artifacts/step-{N}.1/review.md`. **Fix** fixes the findings the evidence supports; its target reads `the files step {N}.1's findings name`, the one target not known when the plan is written.
- **A step that delivers a script** (`/sdlc:script`) sits in a `Development` phase, and its `**Target:**` is the script folder, as `scripts/{name}/`. A script whose logic is TDD'd keeps its tests in the folder's `tests/`.
- **A test-setup phase** is a `Testing` phase placed right before the first TDD phase that needs it, planned where no test project can exercise that code. Its steps create the test project, reference the project under test and register it.
- **`**Artifacts:**`** holds paths relative to `plan.md` of anything a step produced or rests on, or `-`. Nothing generated is written directly in the ticket directory; it goes under `artifacts/`.
- **Progress rows link to their phase heading**: the heading's GitHub slug (lowercase, drop everything but letters, digits, spaces and hyphens, spaces to hyphens), as in `#phase-1-build` for `## Phase 1: Build`.
- **Order of phases**: type-required phases first (see `types.md`; a `bug` with a confirmed diagnosis opens at its fix, [`diagnoses.md`](diagnoses.md#planning-from-a-diagnosis)), then prerequisites of the work (design, data, backend, shared libraries, frontend), then tests and documentation, then a Code Review phase, then deployment. A Human Review phase sits right after the phase it gates, except one gating the last phase that changes code, which follows the Code Review phase. A Proof phase comes last.
- **A Proof phase** plans how the work will be proved ([`proofs.md`](proofs.md)): one step per acceptance criterion of a `user-story`, and one for a `bug`'s repro. Each step's `**Target:**` names the claim in a few words, the environment it is proved in (`local`, or an environment of the product) and the tier it aims for, as in `invitation expiry, qa, T5`; its body names the entry-point surface and the consumer surface, each resolved to a connection through the step's environment. An environment that is not set up for proving is named as a prerequisite (`/sdlc:prove-setup`). A ticket with no acceptance criteria gets one step, `criteria to agree`, which `/sdlc:prove` settles with the developer before proving, as [Claims](proofs.md#claims) says; the plan does not grill for them. Under ship, the plan decides the claims instead, from the ticket's description, one step each, each a decision marked not agreed with the developer, and nothing is written to the ticket. `implement` runs the `local` steps through `/sdlc:prove`; a step in a deployed environment stays `Pending` until the work is deployed there, and is proved then by `/sdlc:deploy`'s offer or a ship run. Other types plan none.

## Upstream

A remote ticket's plan is one comment on its GitHub issue or Azure DevOps work item, and its `plan.md` is that comment's mirror ([ADR 0021](../docs/adr/0021-a-remote-ticket-lives-upstream.md)).

- **The comment** opens with the marker line `sdlc-plan`, then one blank line, then the plan verbatim. Its Markdown is both what a reader sees and what `fetch` parses. Should a ticket ever hold two, the oldest is the plan.
- **First among sdlc's comments.** `plan` posts it; when a journal entry, a proof or a diagnosis is posted first, its `post` verb posts it before that comment, holding the local `plan.md` if there is one (with the pull requests an old `pulls.md` recorded, which it then deletes), else the placeholder `No plan yet.` It is pinned on GitHub where the account can pin; Azure DevOps cannot pin. The ticket's description is never touched.
- **Written through `plan publish`.** `python "${CLAUDE_PLUGIN_ROOT}/shared/sdlc.py" plan publish <ref> --body-file <path>` (adding `--context` when the session has one) posts the comment or edits it in place, then fetches the ticket back. Every change, a step status included, is written to a scratch copy of `plan.md`, published, and read back: never edited in `plan.md` directly. It refuses, writing nothing, over a ticket whose content changed or whose plan was edited elsewhere since the mirror (sync, then revise and publish again), and a plan over GitHub's 65,536-character comment limit. Besides `plan publish`, only `journal post`, `proof post` and `diagnosis post` (opening the comment) and `sync` (adding a pull request to the section) write it. A failed publish leaves `plan.md` as it was: report the error, and change nothing else as though it had landed.
- **`fetch` is the only writer of a remote ticket's `plan.md`.** A ticket without a plan comment keeps its local `plan.md`: a plan from before plans lived upstream, which the one-off migration publishes.
- **The mirror opens with a warning.** `fetch` writes the plan under a `> [!WARNING]` block, then a blank line: the file mirrors the plan comment, linked by the ticket's URL, `fetch` overwrites it, and the plan is changed with `/sdlc:plan` or `plan publish`. A local ticket's `plan.md`, and a remote one's with no plan comment, have none. No write of the comment carries it: `plan publish`, `journal post` and `sync` drop it, matched by its alert line and the words `Local copy of` that open its text, from whatever they are given, a scratch copy of `plan.md` included.
- **A hand edit is kept, never published unasked.** `sync` has `fetch`'s writer rewrite `plan.md` from `raw/` on every run, before it asks upstream, so a deleted `plan.md` comes back offline. A `plan.md` that differs from both the plan `raw/` held before the fetch and the one it holds now, each compared as a write of the comment would send it, was edited by hand: `fetch` and `sync` keep it and report `plan: edited_locally`, and `sync` adds a pull request to the plan `raw/` holds, not to `plan.md`. A `plan.md` from before the ticket had a plan comment is not a mirror: the first plan comment replaces it. What then happens to the edit is the developer's choice ([`sync.md`](sync.md) "Reporting").
- **No absolute path.** Paths differ between machines, so the Workspace names each worktree by repository and branch, and a skill resolves it here: the clone of that repository under the effective `scan_roots`, and its worktree on that branch, or the ticket worktree `guard.md` names under `worktree_root`. The Scan roots and Plain directories tables are left out; a step's target stays relative to its project. Every write of the comment drops them, and the Worktrees table's Path column, from whatever it is given, and cuts any other absolute path, in prose or a `file:///` link, to its last segment, so a plan from before this rule never takes a machine's paths upstream.

## Status

A step's `**Status:**` line holds exactly one value, optionally followed by ` - ` and a one-line note.

| Status        | Means                 | Note                                                    |
| ------------- | --------------------- | ------------------------------------------------------- |
| `Pending`     | Not started           | None                                                    |
| `In Progress` | Started, not finished | **Required**: what is done and what remains             |
| `Blocked`     | Cannot proceed        | **Required**: what blocks it and what would clear it    |
| `Done`        | Finished              | Optional: only where the outcome differed from the step |

- A new plan uses `Pending` only. Never write a bare `In Progress` or `Blocked`.
- A phase's Progress row is derived, never set: any step `Blocked` gives `[!] Blocked`; every step `Done` gives `[x] Done`; any `Done` or `In Progress` step gives `[~] In Progress`; otherwise `[ ] Pending`. A short parenthetical may follow where the count misleads, as in `[x] Done (4 skipped)`.
- Deriving a row rewrites only its Status cell. Every other cell and every row that is not a phase's stay as written, so an older plan's Estimate column, Total row and `(~N hrs)` heading suffixes are read past and left as they are.
- A phase is never `[x] Done` while a step is not `Done`.
- A note says what state a step is in; why it is in that state belongs in the journal.

## Project signals

A project is a directory marked by a build or deployment file. The first match names its technology; add a row only where a file is not listed here.

| File                                                           | Technology                                        |
| -------------------------------------------------------------- | ------------------------------------------------- |
| `*.sln`, `*.csproj`                                            | .NET                                              |
| `package.json`                                                 | Node, or a frontend app when it names a framework |
| `pyproject.toml`, `requirements.txt`, `setup.py`               | Python                                            |
| `pom.xml`, `build.gradle*`                                     | JVM                                               |
| `go.mod`, `Cargo.toml`                                         | Go, Rust                                          |
| `Dockerfile`, `docker-compose.yml`                             | Containerized service                             |
| `*.bicep`, `*.tf`, `azure-pipelines.yml`, `.github/workflows/` | Infrastructure or CI/CD                           |
| `openapi.json`, `swagger.json`, `*.http`                       | API contract                                      |
