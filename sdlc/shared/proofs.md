# Proofs

What a proof is, how far it can be trusted, and how it is reported. `/sdlc:prove` writes proofs. Terms mean what [`GLOSSARY.md`](../GLOSSARY.md) says.

A proof shows that a claim holds in the real world, not only in an isolated or mocked one. It checks the real thing directly: it runs the feature, reads the actual value, calls the live API. A file's modification time, a self-report, cached output and "it compiles" are not proof.

## Claims

A **claim** is one statement about behaviour that a check can settle, such as "an expired invitation is rejected" or "the sync writes only the filtered tenant's file". A proof starts by turning its input into claims:

- **A ticket**: one claim per acceptance criterion, read from the ticket's dedicated field when it has one, else from the criteria in its description. A criterion that bundles several behaviours becomes several claims. A ticket with no criteria, or only `TODO`, has nothing agreed to prove: its criteria are agreed with the user first, as below.
- **A pull request**: one claim per behaviour its body or commits say it adds or changes.
- **A claim text**: the text itself, split where it states several behaviours.

The claim list is shown to the user before anything runs, so a wrong or missing claim is corrected first. Under a [ship run](conventions.md#ship-runs) it is shown and used as written, as a decision. Each claim gets its own verdict.

**Agreeing missing criteria.** The behaviours of the pull requests that deliver the ticket (those its plan lists or `sync` finds) and its plan's phases are proposals, never claims: what a pull request says it does is not what the ticket asked for. The user agrees the criteria through the grilling skill [`companions.md`](companions.md) names, or, without it, a numbered list to confirm or correct. The agreed criteria are written to the ticket after a yes, a remote one through `/sdlc:submit`, so the next proof, the plan and the pull request read the same list; the claims are then read from the ticket. A declined write still proves the agreed criteria. A ship run cannot grill: it decides the claims from the ticket and its pull requests, as decisions, and never writes them to the ticket. Either way, claims the ticket does not hold are marked so in the claim list and the record.

## Tiers

A **tier** is how close a proof's evidence came to what a real user or consumer experiences. A proof aims for the highest tier it can reach, and every verdict names the tier it reached.

| Tier   | Evidence                                                                                                                                                                                                                                     |
| ------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **T5** | Triggered through the claim's entry-point surface as its real user or operator would, and observed on its consumer surface, where its real consumer reads the result: a page in a browser, a live API called as its client would, an asynchronous operation (a job, a workflow run, a sync, a build) started by its own trigger and its output read at the destination. |
| **T4** | The live system observed from inside, through a surface other than the claim's consumer: its database, its logs, its traces or its monitoring.                                                                                               |
| **T3** | Integration or end-to-end tests against real dependencies, run locally: the app launched, containers for its database or queue.                                                                                                              |
| **T2** | Unit tests.                                                                                                                                                                                                                                  |
| **T1** | Static checks: a build, a type check, reading the code.                                                                                                                                                                                      |
| **T0** | Research: documentation or a source that describes the behaviour.                                                                                                                                                                            |

Entry point and consumer are roles a surface plays for one claim ([`surfaces.md`](surfaces.md#roles)), and each is reached through the connection to that surface in the proof's environment; one surface may be both. A web application is only the most common entry point. A backend asynchronous operation's entry point is the surface that starts it (a scheduler, a workflow engine, an operator's command), and its consumer surface is where it wrote. Reading that destination through another surface, such as the database instead of as the consumer would, is T4.

Two kinds of claim follow their own ladders:

- **Performance** (a speedup, a latency, a throughput): a benchmark on a realistic dataset, then production monitoring. Before trusting a number, find what limits it, and rule out that it measured something other than the work it names.
- **A fact about a third party** (what an API or library does): its primary source, then a live call to it.

## Verdicts

| Verdict          | Means                                                                                            |
| ---------------- | ------------------------------------------------------------------------------------------------ |
| **Proved**       | The check observed the claimed behaviour.                                                        |
| **Disproved**    | The check observed behaviour that contradicts the claim, through two independent routes.         |
| **Inconclusive** | The routes disagree, or the environment misbehaved (a timeout, an error unrelated to the claim). |

- **Suspect the observation first.** When a check fails, the way it looked is the first suspect: a wrong selector, a stale page, a query against the wrong tenant, a cached response. Check once more by a second, independent route (a screenshot and the page's text, the API and the database behind it, an asynchronous operation's output and its log) before calling the claim disproved. Where `/sdlc:prove` can, a fresh check runner ([`workers.md`](workers.md)) takes that second route, never told what the first one saw.
- **Inconclusive is never rounded up.** A claim whose routes disagree, or whose environment failed, is reported inconclusive with what was seen, never proved.
- **Prefer a check that can run again.** A short script that performs the check and prints what it saw beats a one-time look: it can be rerun after a fix and its output is the evidence.

## Proof plans

A proof that writes runs only under a **proof plan** the user approved ([ADR 0013](../docs/adr/0013-proof-plans-approve-a-proofs-writes.md)). Reads need none: they follow the connection gates alone.

The plan is shown once, before the first write, with one block per claim that writes:

- **Environment**, and whether it is production.
- **Surfaces**, **connections** and **proof identity**: the entry-point and consumer surfaces, the connection that reaches each in this environment, and whose credential acts.
- **Steps**: the calls or the pages, in order, in a few words each.
- **Writes**: every record created, changed or deleted, and every message, email, notification or webhook a step triggers. A write whose extent the proof cannot know beforehand (an asynchronous operation that deletes whatever is stale) names its bound.
- **Cleanup**: the steps that undo each write, or what stays behind. A `teardown` script that removes exactly what the writes created may be a cleanup step, its `--apply` run listed in the plan.

- **One yes covers exactly the plan**, and only for this run. Anything else is a no: the claims that needed the writes are reported unproven.
- **A deviation stops the run.** About to write what the plan does not list, a different record, an unexpected submit, a write that came from a retry: stop, show the plan amended, and ask again.
- **A write whose outcome is lost is read back, never made again.** A timeout, a crash or output never seen leaves the write's effect unknown, not undone: find it out by reading the system (the asynchronous operation's runs, the record, the destination). Writing again to learn the outcome is a deviation.
- **Writes go through the proof identity** of the environment, never a stronger credential the connection might also hold.
- **Cleanup runs even when a claim fails**, and a cleanup that fails is reported with what it left.
- **Under a [ship run](conventions.md#ship-runs)** a plan that writes is a hard stop: checkpoint, notify, and wait for the yes.

## Scripts

A committed `probe` script ([`script.md`](script.md)) that covers a claim proves it without a new check. Run it with the environment's profile and `--json <path>` into the proof's directory, under its own gate: unprompted on a non-production profile, with a read approval on production. Its groups map onto claims: a group's `PASS` proves its claim, `FAIL` disproves it, `ERROR` or `SKIPPED` leaves it inconclusive. The evidence is the JSON file, cited in the report. Its tier is the tier of what it reaches: T5 through the claim's entry point and consumer surface, T4 from inside, as for any check.

## Production

A proof may run on production, which is often the only place a claim about real traffic, real data or a real integration can be settled. Production keeps every gate of [`connections.md`](connections.md#what-may-run-without-asking) and adds these:

- **Named, never chosen.** A proof runs on production only when the user's message names it, or the user says yes to a question that names the environment as production. A proof never falls back to production because no other environment is set up.
- **Reads** need the connection's read approval, as for any production read.
- **Writes** need a proof plan that names the environment as production, approved after the user's own message asked for a proof on production.
- **Every production write has a cleanup**, or the plan says plainly what stays behind and the user accepts it in the same yes.
- **No write that reaches real people or moves money.** A plan never includes a step that emails, messages or notifies a real user, charges, pays, refunds or transfers anything, or changes what a real user sees. A claim that can only be proved that way is reported unproven on production, with where it could be proved instead.
- **Values read from production stay there.** None goes into a command against a non-production connection, none is saved to a file, and none reaches the proof comment, which holds no screenshot from production.

## The report

The report in chat leads with one row per claim:

| Claim | Verdict | Tier | Method | Evidence |
| ----- | ------- | ---- | ------ | -------- |

- **Method**: what was done, in a few words, and where (`local`, or the environment and connection).
- **Evidence**: what was observed, short enough to read in the row: a value, a status, a count, the name of a screenshot or a captured output. Never a secret, and never personal data from a result.

Below the table, for each claim below T5, one line on why it stopped there and what would reach higher, as in "T3 reached; T5 needs a proof identity in QA". Then anything left unproven and why.

## The proof comment

Each proof run is posted as one comment, written for a reviewer who wants to read and see the result fast ([ADR 0022](../docs/adr/0022-a-proof-is-its-own-comment.md)). It is the proof directory's `comment.md`:

````markdown
sdlc-proof `2026-12-18T14-05-09Z`

✅ 2 proved · ⚠️ 1 inconclusive — QA @ api@8b6f2655

**AC1 · Proved** — Expired invitations are rejected. Look at the red banner: the link is refused, not just hidden.

![AC1: the rejection banner](./ac1.png)

**AC3 · Inconclusive** — The digest is sent once. The job ran, but its log and the inbox disagree on the count.

```text
digest job: 1 sent
inbox:      2 received
```

<details>
<summary>Details</summary>

| Claim | Verdict | Tier | Method | Evidence |
| ----- | ------- | ---- | ------ | -------- |

{the shortfall lines, what was left unproven, each write and its cleanup}

</details>
````

- **The marker** is the comment's whole first line: ``sdlc-proof `{YYYY-MM-DDTHH-MM-SSZ}` ``, the UTC time the proof started, the same name as its directory. A comment whose first line does not match is not a proof.
- **The headline line** comes first: the count of each verdict present, as `✅ N proved`, `⬜ N unproven`, `⚠️ N inconclusive` and `❌ N disproved`, then the environment and the commit proved (`{repository}@{short sha}`).
- **One block per claim**, ordered proved, unproven, inconclusive, disproved, each keeping its criterion number (`AC3`) or, for a claim not on the ticket, its number in the claim list. The claim in a few words and its verdict in bold, then one callout sentence saying what to look at, then one piece of evidence.
- **The evidence is a screenshot only when seeing it is key** to the reviewer's judgement: a page, a rendered state, a visible change, a before and after pair only for a claim about a visible change. Each one is cropped to the region that settles the claim, with the deciding element outlined ([`connections/web.md`](connections/web.md)). Otherwise it is well-structured text: a sentence, or a code block of at most 5 lines holding the deciding value. API, data and local-run evidence is never an image of a terminal.
- **The details** come last, inside `<details>`: the full report table, the shortfall lines, what was left unproven, and each write with its cleanup. On Azure DevOps `proof post` turns the block into a `#### Details` heading.
- **A production proof posts text only:** no screenshot and no value read from production, its evidence described in words.
- **Masking.** A screenshot shows only the proof identity's own test data. A crop that would show anyone else's data is masked, or the claim gets a text callout in its place.
- **Posted once, never edited.** A rerun is a new directory and a new comment; a failed or inconclusive run is posted like any other.

## The record

A proof is reported in chat, and kept where a later reader finds it:

- **With a ticket**, under its `artifacts/proofs/{YYYY-MM-DDTHH-MM-SSZ}/`, the UTC time the proof started, as [`artifacts.md`](artifacts.md) says, a session cache of this machine: each check's script, its captured output and its full screenshots, a check runner's included, and `comment.md`, the proof comment exactly as posted, with the cropped images it references beside it. `comment.md`'s details hold the claims and where they came from (the ticket's criteria; agreed with the user but not on the ticket; or decided by a ship run, not agreed with the developer), the environment, the commit proved (`{repository}@{short sha}` per repository) and how it is known: read from the deployed build (an image tag, a release, a version endpoint), or assumed, with what it was assumed from. Append-only: a proof run again writes a new directory. A production result is never saved: its row's evidence is described in words, and its scripts are kept without their output.
- **On the ticket**: `python "${CLAUDE_PLUGIN_ROOT}/shared/sdlc.py" proof post <ref> --dir <proof directory>` posts `comment.md` as the proof comment, its images attached, mirrors it into the ticket's `proofs/`, and reports the comment's URL on GitHub. On a local ticket it writes the same body to `proofs/{YYYY-MM-DDTHH-MM-SSZ}.md`, its images beside it in `proofs/{YYYY-MM-DDTHH-MM-SSZ}/`. A failed post leaves the directory as it was, to post again with the same command.
- **In the pull request**: `/sdlc:pr` puts the verdict table under `## Evidence`, one row per claim (claim, verdict, tier, environment, commit), stating results, never restating the acceptance criteria, each row linking the proof comment it came from. A local ticket's rows link nothing.
- **Without a ticket**, with a pull request: `proof post --pr {owner}/{repository}#{n} --dir <proof directory>` posts the comment on the pull request, and nothing is mirrored. In an environment, the proof directory is kept under the environment's `proofs/{YYYY-MM-DDTHH-MM-SSZ}/`, laid out as a ticket's proof directory is, so the next proof there, `/sdlc:prove-setup`'s check among them, can read what this one found ([`environments.md`](environments.md#proofs-without-a-ticket)). A production environment's results are never saved, as above. Proved `local` with no ticket and no pull request: chat only, the scripts left in the session's scratchpad.

A passing script is worth keeping as a test when the project already has an end-to-end suite: offer once to turn it into one, in the suite's own framework and conventions. Without such a suite, nothing is offered: a suite is a decision of its own.
