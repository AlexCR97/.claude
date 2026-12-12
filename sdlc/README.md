# sdlc

Agentic software development life cycle: intake, plan, implement and document. A Claude Code plugin that mirrors a GitHub issue or an Azure DevOps work item (or adopts a spec, text or an idea) into a local store, then plans, implements, checkpoints and documents it, keeping what a later session needs on disk.

Every skill but `/sdlc:setup`, `/sdlc:import` and `/sdlc:connect` is model-invokable ([ADR 0007](docs/adr/0007-skills-are-model-invokable-and-gate-themselves.md)): the model may run one when its description fits the request, and one sdlc skill may run another. Each description says narrowly when its skill applies, and a skill that writes outside the machine asks before it does. `setup` and `import` rewrite the SDLC home, and `connect` writes connection and environment files and a global rule, so they stay explicit-only (`disable-model-invocation: true`) and run only when you type them. `/sdlc:query` is model-invokable when your request names a connection, or when a question, research or a report needs live data from systems that have one; it confirms any connection it infers before using it ([ADR 0011](docs/adr/0011-queries-infer-connections-and-approve-reads-per-session.md)), and [shared/connections.md](shared/connections.md) is the policy. A ship run passes the `ship` flag, which waives every confirmation but the hard stops and the steps only you can take; [shared/conventions.md](shared/conventions.md#ship-runs) has the rules.

## Skills

| Skill               | Takes                                                                                                                                    | Produces                                                                                                                                                                                                                                                                                                                               |
| ------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `/sdlc:setup`       | A source to bind (an Azure DevOps organization and project, a GitHub owner and repository), defaults, scan roots, or the session context | The config files under the SDLC home; once per binding                                                                                                                                                                                                                                                                                 |
| `/sdlc:intake`      | A GitHub issue, an Azure DevOps work item, a spec file, pasted text or an idea, or nothing (the current branch's work)                   | A ticket: the upstream mirror under `raw/` and its journal in `journal/`, or a local ticket, plus `ticket.json`                                                                                                                                                                                                                        |
| `/sdlc:plan`        | A ticket reference, or a non-ticket input, and optionally directories                                                                    | The plan (`plan.md`, or on a remote ticket the plan comment it mirrors): phased, file-level, with test-first phases where a seam allows, and under ship a code review phase by the companion after the code; re-run to update step status                                                                                              |
| `/sdlc:implement`   | A ticket and the phases to run (`all`, or a list)                                                                                        | Code changes, built and tested; step status kept in the plan, published upstream on a remote ticket; a bug's cause diagnosed with the companion when installed, unless a confirmed diagnosis already named it. Never touches a protected branch, never commits unasked                                                                                                                |
| `/sdlc:checkpoint`  | A ticket and an optional note                                                                                                            | A journal entry (where the code is, what was done and decided, what blocks, the next action), posted as a comment on a remote ticket, and the plan's step statuses, published there too                                                                                                                                                |
| `/sdlc:resume`      | A ticket                                                                                                                                 | One briefing ending in the single next action, including what changed upstream; writes only what its sync writes                                                                                                                                                                                                                       |
| `/sdlc:rescope`     | A ticket that has a plan, and optionally its new requirements                                                                            | The ticket re-scoped when late requirements change it: its new scope settled (accepted from the ticket, or agreed through the companion's grilling) and written to it first, the plan revised around delivered work (no `Done` step reopened, a merged pull request never reused), a finished ticket reopened or followed up, and a journal entry; never under ship |
| `/sdlc:submit`      | One ticket to create or edit upstream, with a to-spec or to-tickets body if you have one                                                 | A GitHub issue or Azure DevOps work item, written only after a preview and an explicit yes                                                                                                                                                                                                                                             |
| `/sdlc:document`    | A ticket and phase, paths, or `all`                                                                                                      | Edits to the README of each project the change touched, and to the repository's glossary and ADRs through the companion when the change brings new terms or decisions; never commits                                                                                                                                                   |
| `/sdlc:commit`      | Optionally a ticket and its phase, and `push`                                                                                            | The phase's or session's changes committed per repository, linking the ticket when there is one; asks first unless shipping                                                                                                                                                                                                            |
| `/sdlc:pr`          | Optionally a ticket, and `ready` to mark its pull request ready for review                                                               | A draft pull request per repository the work changed, linking the ticket when there is one; ready on `ready`; listed in the plan's Pull requests section                                                                                                                                                                               |
| `/sdlc:deploy`      | An environment, and optionally a ticket                                                                                                  | The work deployed by a delegate skill, a project command or manual steps; a missing environment handed to `/sdlc:connect`; production always asks; then offers `/sdlc:prove` there                                                                                                                                                     |
| `/sdlc:prove`       | A ticket, a pull request or a claim                                                                                                      | A verdict per claim (proved, disproved or inconclusive) with the tier of evidence it reached, from tests on this machine up to the real entry point of a live environment, and how each was checked, posted on the ticket as its own proof comment with its key screenshots; a ticket's missing acceptance criteria agreed with you first and written to it after a yes |
| `/sdlc:prove-setup` | An environment, and a ticket or product                                                                                                  | The environment made provable at T5, agreed in a grilling interview: its instructions on how to act there (which surfaces are entry points and where consumers read), what holds of a surface in every environment in that surface's instructions, and any missing environment, surface or member connection handed to `/sdlc:connect` |
| `/sdlc:ship`        | A ticket reference, or a spec file, text or an idea, and an end point (`pr`, the default, or an environment)                             | The whole cycle in one unattended run: a ticket branch with one commit per phase, a code review phase after the code when the companion is installed, a ready pull request, a deployment to the end point and its proof there; waits only where you must act                                                                           |
| `/sdlc:export`      | Nothing (the whole SDLC home), a namespace, `{namespace}/{product}` or a ticket reference, and optionally where to write it              | An archive: a zip of that scope's directories (a remote ticket as its `ticket.json` alone), the config files above it and a manifest, for `/sdlc:import` on another machine                                                                                                                                                            |
| `/sdlc:import`      | An archive `/sdlc:export` wrote                                                                                                          | The archive merged into the SDLC home after a report and a yes: missing files added, conflicts asked per ticket, nothing deleted                                                                                                                                                                                                       |
| `/sdlc:evict-tickets` | Nothing (the whole SDLC home), a namespace, `{namespace}/{product}` or a ticket reference | The local copy of each delivered remote ticket (closed upstream, no pull request open) deleted after a listing and one yes, held-back and unreadable ones kept; on a separate yes, its clean, pushed worktrees and merged local branches too. Never a local ticket, never upstream; a ship run only reports what could go |
| `/sdlc:connect`     | `new`, to set up a connection to a database or API, the surface it reaches, or an environment, or `check`, to review them and the rule   | A connection directory naming its surface, with its descriptor and a secrets file of empty placeholders for you to fill in, a surface with its kind and specs, or an environment with its members and the products naming it, and the always-loaded rule; explicit-only, and never reads a secret                                      |
| `/sdlc:query`       | Connections by name, or none to infer them, what to look at, and optionally `save`                                                       | The answer, from commands run through each connection with its credentials masked; inferred connections confirmed first, production read once named or confirmed, writes only after a yes                                                                                                                                              |
| `/sdlc:troubleshoot` | A ticket, or a symptom in your own words, and optionally the environment where it shows                                                  | The issue's cause, found by reading live systems through their connections and ruling out ranked hypotheses, as a diagnosis: confirmed, probable or undetermined, with its evidence, impact and next step. Always posted as its own comment on the ticket, unasked; started from a symptom, it files that ticket at the end, after a yes, when work remains, and otherwise ends in chat. Reproduces only when reads cannot settle it, never on production, under one approved plan. Never fixes anything |
| `/sdlc:script`      | A kind (`one-off`, `provision`, `teardown`, `probe`, `migrate`, `reconcile`, `report` or `wizard`), what the script does, and optionally a ticket | A standalone script folder that runs with `uv run` and a profile, without the plugin: commands that plan before they write and write only with `--apply`, guard production and mask secrets, with its profiles, README and verification ([shared/script.md](shared/script.md))                                                         |

## The cycle

```mermaid
flowchart TD
    G["/grill-me or /grill-with-docs ◆"] --> S["/to-spec ◆"]
    S --> T["/to-tickets ◆"]
    T -->|"GitHub issues"| I
    S -->|"or one ticket at a time"| SUB["/sdlc:submit (Azure DevOps)"]
    SUB --> I
    SETUP["/sdlc:setup (once per binding)"] -.-> I
    SHIP["/sdlc:ship (intake to a ready pull request or a deployment in one run; waits only where you must act)"] -.-> I
    I["/sdlc:intake"] --> P["/sdlc:plan"]
    TS["/sdlc:troubleshoot (a bug, or a symptom with no ticket yet)"] -.->|"a diagnosis on the ticket"| P
    I -.->|"a bug seen in a live system"| TS
    P --> M["/sdlc:implement"]
    M --> D["/sdlc:document (offered after each phase)"]
    D --> CM["/sdlc:commit"]
    CM --> C["/sdlc:checkpoint"]
    C -->|"next phase"| M
    C --> PR["/sdlc:pr (draft)"]
    PR -.->|"when you want one"| CR["/mattpocock-skills:code-review ◆"]
    CR -.-> PRR
    PR --> PRR["/sdlc:pr ready"]
    PRR -.->|"to an environment"| DEP["/sdlc:deploy"]
    DEP -.-> PRV["/sdlc:prove (set up by /sdlc:prove-setup)"]
    C -.->|"new session"| R["/sdlc:resume"]
    R --> M
    P -.->|"late requirements"| RS["/sdlc:rescope"]
    RS -.-> M
```

◆ A [companion](#companion-mattpocock-skills) skill you run yourself. sdlc runs a few more of the companion's skills itself, where the table under Companion says.

1. **Think.** Settle the idea's decisions with `/grill-me`, or with `/grill-with-docs` to record ADRs and glossary terms as you go. Write the result up with `/to-spec`, then split it into tickets with `/to-tickets`. The decisions now live in the ticket, so `/sdlc:plan` plans from them without asking again.
2. **File.** `to-tickets` publishes to GitHub itself. For Azure DevOps, or to create or change a single ticket, use `/sdlc:submit`, one ticket at a time.
3. **Intake, plan, implement.** `/sdlc:intake`, then `/sdlc:plan`, then `/sdlc:implement`. For a bug that shows in a live system, run `/sdlc:troubleshoot` before the plan: a confirmed diagnosis lets the plan open at the fix instead of an investigation, and any other gives the investigation its start ([shared/diagnoses.md](shared/diagnoses.md), [ADR 0025](docs/adr/0025-troubleshooting-observes-before-it-reproduces.md)). `implement` offers `/sdlc:document` after each phase, and hands a step that delivers a script to `/sdlc:script`.
4. **Deliver.** `/sdlc:commit` commits a phase, `/sdlc:pr` opens its pull request as a draft and `/sdlc:pr ready` marks it ready, and `/sdlc:deploy <environment>` deploys it, offering a `wizard` script from `/sdlc:script` for a long manual procedure. `/sdlc:prove` then shows it works there, running a committed `probe` script as evidence where one covers a claim: a verdict per acceptance criterion, at the most realistic tier the environment allows, once `/sdlc:prove-setup` has made it provable. Each asks before it writes outside the machine. Before marking it ready, run `/mattpocock-skills:code-review` when you want a review: outside a ship run, when to review is your call. Once the ticket is delivered, closed upstream with nothing left open, `/sdlc:evict-tickets` removes its local copy.
5. **Or ship it.** `/sdlc:ship <ticket> [pr | <environment>]` runs steps 3 and 4 unattended: intake, for a bug with no confirmed diagnosis `/sdlc:troubleshoot`, a plan whose open choices it decides itself, one ticket branch, and per phase implement, document, commit and checkpoint, with a code review phase after the ones that change code when the companion is installed, whose fixes are that phase's commit; then a ready pull request listing any findings left among its decisions, and the deployment to the end point and a read-only proof there ([ADR 0014](docs/adr/0014-a-ship-run-proves-after-deploying.md)). It waits only at a hard stop or a step only you can take (setting up a missing environment, a manual deployment step, a skill only you may type), and at each it checkpoints, sends a push notification and waits for you. Every decision it made is in the journal; those a reviewer must weigh are Pre-merge lines in the pull request body. A phase still failing after one fix ends the run: that phase stays uncommitted and `Blocked`, the earlier ones are pushed, and the pull request stays a draft naming the failure ([ADR 0008](docs/adr/0008-a-ship-run-may-commit-push-and-open-pull-requests.md)).
6. **Stop and come back.** `/sdlc:checkpoint` before attention leaves the ticket; `/sdlc:resume` first thing in a fresh session. On a remote ticket, checkpoint posts the journal entry as a comment on the issue or work item, always ([ADR 0009](docs/adr/0009-a-remote-tickets-journal-lives-upstream.md)), and the plan lives there too, as one `sdlc-plan` comment every plan change is published to ([ADR 0021](docs/adr/0021-a-remote-ticket-lives-upstream.md)); the entry reaches `journal/` only by mirroring that comment back, and a failed post is only warned about ([ADR 0017](docs/adr/0017-a-remote-tickets-journal-is-written-only-by-its-mirror.md)). `/sdlc:resume` on another machine mirrors the entries and the plan back as it syncs, so it starts from the latest; artifacts stay on the machine that made them.
7. **Re-scope late requirements.** When new requirements change a ticket after it was planned, even after its pull request opened or merged, `/sdlc:rescope` writes the new scope to the ticket first, then revises the plan around the work already delivered, and asks whether a finished ticket is reopened or followed up by a new one ([ADR 0024](docs/adr/0024-a-re-scope-keeps-delivered-work.md)). It always asks; `/sdlc:implement` or `/sdlc:ship` then carries on from the revised plan.
8. **Once per binding.** `/sdlc:setup` binds a repository or project to a namespace and product, so `intake` can file what it mirrors.

## How work enters the cycle

- **A symptom with no ticket yet:** `/sdlc:troubleshoot "the nightly export misses tenants"`. It investigates first, and files a ticket at the end, after a yes, only when work remains.
- **A to-tickets or to-spec issue on GitHub:** `/sdlc:intake 1234`, `/sdlc:intake acme/billing-app#1234` or the issue URL. Its repository must be bound by `/sdlc:setup`. The same input again refreshes the mirror.
- **An Azure DevOps work item:** `/sdlc:intake 1234` or its URL, with its team project bound.
- **A spec file, pasted text or an idea:** `/sdlc:intake docs/spec.md` or `/sdlc:intake "retry failed invoice exports"`. It becomes a local ticket after one confirmation showing its reference, type and directory; a file's path is kept as `origin`.
- **The current branch:** `/sdlc:intake` with no argument offers a local ticket titled from the branch and asks what the work is. A branch never identifies an existing ticket.
- **Adoption in any skill:** `plan`, `implement`, `checkpoint` and `resume` accept the same non-ticket inputs and adopt them first, as [shared/adoption.md](shared/adoption.md) says.

## Install

```bash
claude plugin marketplace add AlexCR97/.claude
claude plugin install sdlc@alexcr97
```

The marketplace is `alexcr97` ([.claude-plugin/marketplace.json](../.claude-plugin/marketplace.json)) and the plugin is `sdlc`. Install its companion too, as the next section says. The scripts need Python 3.11 or newer, as `python` or `python3`, plus `git`, and `gh` or `az` for the sources you use; both CLIs hold the credentials.

## Companion: mattpocock-skills

Strongly recommended. sdlc is built to work alongside [mattpocock-skills](https://github.com/mattpocock/skills): the cycle starts with its skills, and six sdlc skills run its skills when it is installed. Every sdlc skill still works without it, falling back to its own behaviour, and the first one in a session that would have used it says once what is missing ([ADR 0012](docs/adr/0012-mattpocock-skills-is-a-recommended-companion.md)).

```bash
claude plugin install mattpocock-skills@claude-plugins-official
```

| Where                                    | Companion skill                                                | Run by                              | Without it                                      |
| ---------------------------------------- | -------------------------------------------------------------- | ----------------------------------- | ----------------------------------------------- |
| Think, before `/sdlc:intake`             | `/grill-me`, `/grill-with-docs`, `/to-spec`, `/to-tickets`     | You                                 | `/sdlc:intake` takes an idea or a spec as it is |
| `/sdlc:implement`, a bug's investigation | `diagnosing-bugs`                                              | `implement`, under a ship run too   | The phase runs as its steps say                 |
| `/sdlc:document`                         | `domain-modeling`, for new terms and hard-to-reverse decisions | `document`, not under a ship run    | Only the README is updated                      |
| `/sdlc:prove`, a ticket with no criteria | `grilling`, to agree them                                      | `prove`, not under a ship run       | A numbered list to confirm or correct           |
| `/sdlc:prove-setup`                      | `grilling`, for the setup interview                            | `prove-setup`                       | A numbered list to confirm or correct           |
| `/sdlc:rescope`, scope not yet on the ticket | `grilling`, to settle the new requirements                 | `rescope`                           | A numbered list to confirm or correct           |
| A ship run's plan, after the code        | `code-review`, with one round of fixes                         | `plan` adds it, `implement` runs it | Not planned, or skipped when it runs            |
| Before `/sdlc:pr ready`, outside ship    | `/mattpocock-skills:code-review`                               | You, when you want one              | -                                               |

Where both plugins solve the same problem, sdlc's own skill runs: `pr` writes its own body, `implement` and its TDD note stay sdlc's, and `checkpoint` and `resume` carry a session over. [shared/companions.md](shared/companions.md) is the list the skills read.

## Workers

Three skills hand bounded work to workers, subagents that keep file dumps, diffs and build logs out of your session ([ADR 0019](docs/adr/0019-skills-hand-bounded-work-to-workers.md)):

| Skill             | Hands to a worker                                                                                                                                                 |
| ----------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `/sdlc:implement` | Each ordinary or TDD phase, under ship or a run of two or more phases (a single phase you run stays in your session); a Code Review phase's review and its fixes |
| `/sdlc:plan`      | The reads of a workspace that spans two or more repositories, one explorer per repository                                                                         |
| `/sdlc:prove`     | Two or more independent read-only checks, and every failed claim's independent re-check                                                                           |

A worker never asks you anything, never writes outside the machine and never sets a step status: it returns a short report, keeps its full report under the ticket's `artifacts/workers/`, and the skill that dispatched it checks the work, says each decision in your session and does the rest. Only your session dispatches workers. [shared/workers.md](shared/workers.md) has the rules.

## Develop

Load the plugin from a checkout, without installing it:

```bash
claude --plugin-dir path/to/sdlc
claude plugin validate path/to/sdlc
```

Run the tests from the repository root:

```bash
uvx --python 3.14 --with pytest pytest sdlc/tests -q
```

Tests run the `sdlc.py` command line against a scratch `SDLC_HOME`, with `gh` and `az` replaced by launcher stubs; nothing reaches the network. The script templates in `shared/script/templates/` are tested the same way: each test copies them, with the fixture commands in `tests/fixtures/scripts/`, into a temporary script folder and runs a command against a profile there, with the browser replaced by a stub that records the URL.

Lint and type-check the templates from `shared/script/templates/`:

```bash
uvx ruff check . && uvx ruff format --check . && uvx ty check --extra-search-path . .
```

## Data

Everything lives under the SDLC home, `~/.sdlc` or `$SDLC_HOME`:

```
{namespace}/{product}/{source}/{id}/
    ticket.json  raw/  plan.md  journal/  proofs/  diagnoses/  artifacts/
```

| File                                 | Level       | Holds                                                                                                                 |
| ------------------------------------ | ----------- | --------------------------------------------------------------------------------------------------------------------- |
| `sdlc.json`                          | the home    | `default_namespace`, `default_source`, `scan_roots`, `protected_branches`, `sensitive`, `worktree_root`               |
| `{namespace}/namespace.json`         | a namespace | the same keys (`default_product` instead of `default_namespace`), and the namespace-level source coordinates          |
| `{namespace}/{product}/product.json` | a product   | the same keys, the product-level source coordinates, and `environments` (the names of the environments it deploys to) |
| `…/{id}/ticket.json`                 | a ticket    | its record, keyed as [shared/store.md](shared/store.md) lists                                                         |

Connections sit beside the tickets in `.connections/` (or the directory `$SDLC_CONNECTIONS_HOME` names), one directory per profile: a `connection.json` descriptor that the model reads and that names the surface the connection reaches, an optional `instructions.md` holding only what is critical to using the system (at most 200 lines), and an optional `.env` of credentials that it never opens. The folder starts with a dot, so it is never a namespace and a whole-home export never includes it. Surfaces sit beside them in `.surfaces/`, one directory per surface, what a system exposes whatever the environment: a `surface.json` holding its `kind` and optionally its `specs` and `keywords`, and an optional `instructions.md` true in every environment ([shared/surfaces.md](shared/surfaces.md), [ADR 0016](docs/adr/0016-surfaces.md)). Instructions are read in three layers: the surface's, the connection's, then the environment's. Environments sit beside them in `.environments/`, one directory per environment: an `environment.json` stating whether it is production and listing its member connections, an optional `instructions.md` on acting there as a real user or consumer, and `proofs/` for proofs made there without a ticket. `local`, this machine, always exists and is never production; its directory is optional ([shared/environments.md](shared/environments.md), [ADR 0015](docs/adr/0015-environments-are-first-class.md)). A product names the environments it deploys to, and sees their members. A `namespace.json` or `product.json` may also list connections outside any environment by profile name under `connections`, each entry able to mark a profile production. An entry never holds a credential, and a product's list replaces its namespace's.

The inner level wins. [GLOSSARY.md](GLOSSARY.md) defines the terms, [shared/conventions.md](shared/conventions.md) the filing, mirror, path and ship-run rules, and `/sdlc:setup` the keys. Specific formats sit beside it in [shared/](shared/): [store.md](shared/store.md) (the layout and `ticket.json`), [archive.md](shared/archive.md) (the archive and its manifest), [plan.md](shared/plan.md), [journal.md](shared/journal.md), [sync.md](shared/sync.md), [artifacts.md](shared/artifacts.md), [connections.md](shared/connections.md) (connections: the directory, its files and their policy), [surfaces.md](shared/surfaces.md) (surfaces: their kinds, their roles in a proof and the three layers of instructions), [environments.md](shared/environments.md) (environments: their members, instructions and proofs), [guard.md](shared/guard.md), [tdd.md](shared/tdd.md), [types.md](shared/types.md), [proofs.md](shared/proofs.md) (claims, tiers, verdicts and the proof report), [diagnoses.md](shared/diagnoses.md) (a diagnosis's verdicts, its comment, what it may show of production, and how a plan uses it), [script.md](shared/script.md) and [script/](shared/script/) (the script contract, one doc per kind and the templates) and [companions.md](shared/companions.md) (the companion skills sdlc runs, and what it does without them).

## Scripts

Skills call `python "${CLAUDE_PLUGIN_ROOT}/shared/sdlc.py" <verb>`. There are fourteen verbs, each for work that must come out identical every time:

- `resolve`: report the ticket directory for a reference, or where a new ticket would be filed; read-only.
- `fetch`: mirror an issue or work item into `raw/`, its journal entries into `journal/`, its proof comments into `proofs/` (their images recorded, not downloaded), its diagnosis comments into `diagnoses/`, and its `sdlc-plan` comment into `plan.md`, under a warning that the file is its mirror, not to edit (a ticket with no plan comment keeps its local `plan.md`, with no warning), keeping a mirror edited by hand and reporting it as `plan: edited_locally`; `--check` compares revisions without writing, and says when only journal entries, proof comments and diagnosis comments moved; `--journal` mirrors only the journal entries, as `checkpoint` does after posting.
- `sync`: refresh a ticket's mirror (its `plan.md` included) when it changed upstream beyond this machine's journal posts, rewrite a remote ticket's `plan.md` from the mirror otherwise, without asking upstream, keep a mirror edited by hand and report it as `plan: edited_locally`, and read live the status of each pull request that delivers it: those the plan's `## Pull requests` section lists, those headed by a Workspace branch (found by its repository under the `scan_roots` when the row has no path here), and those the ticket links natively; one not yet listed is added to the section, upstream when the plan is published, to the plan the mirror holds rather than to `plan.md`; it also reports whether the ticket is delivered (`delivered`, with `delivered_reason`): final upstream, a closed GitHub issue or an Azure DevOps work item whose state's category is `Completed` or `Removed`, with no pull request still open, a draft or on an unknown host; which skills run it, and when, is in [shared/sync.md](shared/sync.md).
- `plan publish`: write a remote ticket's plan upstream as its one `sdlc-plan` comment, without the mirror's warning, posted (and pinned on GitHub) the first time and edited in place after, then fetch the ticket back; it refuses when the ticket changed upstream beyond sdlc's own comments, or its plan was edited elsewhere (`plan_changed`), and a plan longer than GitHub's comment limit.
- `journal post`: post a journal entry, in its posted form, on a remote ticket, first posting an `sdlc-plan` comment when the ticket has none, holding its local `plan.md` or else a placeholder, then mirror the journal back.
- `proof post`: post a proof directory (`comment.md`, opening with its `sdlc-proof` marker, and the images it references by path) as one comment, each image attached: on GitHub with `gh issue comment --attach`, on Azure DevOps uploaded as a work item attachment with `curl` and shown inline (with any `<details>` block posted as a `####` heading); first posting an `sdlc-plan` comment when the ticket has none, then mirror the proofs back into `proofs/`; `--pr owner/repository#n` posts it on a pull request with no ticket and mirrors nothing. On a local ticket it keeps the proof in `proofs/{time}.md`, its images in `proofs/{time}/`. Below `gh` 2.99, or when an image cannot be uploaded, it posts the text with each image named as left out. It refuses a proof already upstream and an image the directory lacks, before any write.
- `diagnosis post`: post a diagnosis, opening with its `sdlc-diagnosis` marker, as one text comment on a remote ticket, first posting an `sdlc-plan` comment when the ticket has none, then mirror the diagnoses back into `diagnoses/`; on Azure DevOps any `<details>` block is posted as a `####` heading. On a local ticket it keeps the diagnosis in `diagnoses/{time}.md`. It refuses a diagnosis already on the ticket before any write.
- `guard`: answer whether an operation on a repository or branch is allowed under the protected-branch policy.
- `effect`: vet a script's side effects (including a `sensitive` target) before it runs.
- `archive export`: write the SDLC home, or one namespace, product or ticket of it, to a zip with a manifest, a remote ticket as its `ticket.json` only, since the rest is fetched anew; never writes inside the home.
- `archive import`: report, as JSON, what merging an archive into the home would add, merge and ask about (a remote ticket arrives as its record without a revision, so the next `sync` mirrors it; any other file of one is left out and named); with `--apply`, the digest and a choice per conflicting ticket, write that merge.
- `evict`: list the delivered remote tickets in the SDLC home, or in one namespace, product or ticket of it, judged live as `sync` judges them without writing the mirror: those `delivered`, those `gone` upstream (the ticket answers not found while its repository or project reads), those `held_back` because the directory holds what upstream lacks (a `plan.md` edited by hand or never published, or a `journal_unmirrored` check) or because the plan comment has numbered phases not `[x] Done` (the Prerequisites row aside), and those `skipped` because their state or pull requests could not be read (a pull request on an unknown host, a mirror never fetched); with `--apply` and the listing's `--digest`, delete each delivered and gone ticket's whole directory, and its source directory once empty, refusing a batch that changed since the listing; `--include <ticket>` adds a held-back one, and is refused when it names none. Each listed ticket names the worktrees its plan's Workspace finds on this machine, whether each is removable (a linked worktree, clean, its commits pushed) and whether its branch may go (a pull request it heads merged); `--worktrees` removes those with the batch, deleting the local branch with `git branch -D` and never a remote one. It never lists a local ticket and never writes upstream.

- `connection list`: list the connections with their surface, the kind and spec links taken from it, production mark, keywords (the connection's, its surface's and its environment's), public values and whether they have instructions, the environment each is a member of, and with `--context` apply that context's `connections` registry and the members of the environments it names (an environment's mark wins); `connection check` validates each connection, and exits 1 when any has a problem. Neither prints a secret. `connection run <profile> -- <command>` runs the command with the connection's variables in its environment only and prints one JSON envelope holding its exit code and output, the secrets masked; it refuses a production connection or a `sensitive` target with exit 4 until `--approved`, and `--dry-run` reports the variable names and any refusal without running anything. Both refuse a connection whose surface is missing, pointing to `/sdlc:connect`. Its options go before the profile.
- `surface list`: list the surfaces with their kind, spec links, keywords, whether they have instructions, and the connections naming each; `surface check` validates each one, warns about a missing local spec or a surface no connection names, and exits 1 when any has a problem.
- `environment list`: list the environments, `local` always among them, with their production mark, members, keywords, whether they have instructions, and the products naming them; `environment check` validates each one and the products' `environments`, and exits 1 when any has a problem.

[ADR 0006](docs/adr/0006-scripts-and-instructions-are-for-mechanical-work-only.md) explains why there are so few.
