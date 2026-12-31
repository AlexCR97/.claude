---
name: troubleshoot
description: Troubleshoots an issue in a live system, finding its cause from evidence read through connections (databases, APIs, logs) and posting a diagnosis (confirmed, probable or undetermined) on its ticket, or on one it files at the end. Use when asked to troubleshoot, find the root cause or say why something fails in an environment. It stops at the diagnosis and fixes nothing.
argument-hint: "[<ticket reference> | \"<symptom>\"] [--env <environment>] [ship]"
---

# Troubleshoot

Read the [runtime](../../shared/runtime.md) first. Resolve `{sdlc}` from this skill before using paths.

Find what causes the issue the invocation names, from what live systems show, and leave a diagnosis on a ticket. Run scripts as `python "{sdlc}/shared/sdlc.py" <verb>` (`python3` where that is the interpreter's name). The verdicts, the production evidence rule and the comment are `{sdlc}/shared/diagnoses.md`; read it first. Terms mean what `{sdlc}/GLOSSARY.md` says.

## Inputs

- **The issue**, one of:
  - a ticket reference, resolved with `resolve <reference>` (with `--context {namespace}[/{product}]` when the session has one); a remote ticket not in the store yet goes through `/sdlc:intake` first;
  - a symptom in the user's words. The ticket comes at the end (step 8).

  Absent: the ticket this session has been working on, else ask what is wrong.
- **`--env <environment>`**: where the issue shows, matched against `environment list`. It approves nothing: a production connection there still needs its read approval (step 2). Absent: read it from the ticket or the user's words, else ask.
- **`ship`**: the [ship flag](../../shared/conventions.md#ship-runs), always with a ticket. [Under a ship run](#under-a-ship-run) says what changes.

## Steps

1. **Read the report.** Note the UTC time: it names this run. A ticket: `sync <reference>` (with `--context`), then its mirror under `raw/` or its `raw/ticket.md`, and the newest file in its `diagnoses/`, whose ruled-out hypotheses and missing checks are where this run starts, and whose cause, a confirmed one too, is a hypothesis to test again. Then frame the issue in chat, in four lines: the **symptom** as someone observed it, the **expected** behaviour and what says so, **when** it happens and since when, and **who** is affected. Ask for whichever line neither the report nor live data can fill.
2. **Choose the connections** as steps 1 and 2 of [`/sdlc:query`](../query/SKILL.md#steps) say: named ones as named, inferred ones confirmed in one question, production in a question of its own, and each one's instructions read in their three layers. Start from the members of the environment where the issue shows, and cover each system the symptom passes through. Every call in the steps below goes out as steps 3 and 4 there say, through `connection run`, under the gates of [What may run without asking](../../shared/connections.md#what-may-run-without-asking).

   A system the investigation needs that has no connection: name it, say that `/sdlc:connect` sets one up, and go on with the rest. What it would have shown is a missing check in the verdict. With no way to look at the symptom at all, skip step 3: the causes are ranked from the report and the code, and the verdict is at most probable.
3. **Confirm the symptom** in live data: find at least one affected case, and count how many there are and since when. Not found: suspect the observation first (the wrong environment, tenant, time zone or time window), and look again by a second route. Still not there: the verdict is undetermined, not observed now, with what was checked; go to step 7. A read that failed or was refused shows nothing either way: it is a missing check, never an absence.
4. **Rank the hypotheses.** Read the code the symptom passes through, and what changed around the time it began: commits, deployments, configuration, data volume. List three to five causes, most likely first, each **falsifiable**: the cause, what live data must show if it is true, and the result that would rule it out. Show the list before testing any; the user may re-rank it or add what they know. Go on without waiting.
5. **Rule causes out.** Pick the read that separates the most hypotheses, run it, and say what it ruled out.
   - **Halve the path.** Where data crosses several systems, check it at the boundary in the middle: right there puts the cause after it, wrong puts it before.
   - **Compare with a working case.** Take the most similar case that works, list every difference, and test each difference as a hypothesis.
   - **Suspect the observation first.** A surprising result is checked by a second route before it rules anything out.
   - **Keep the list honest.** Update it after each check. When every hypothesis is ruled out, write new ones from what the checks showed.

   Done when one cause passes the four checks of [Verdicts](../../shared/diagnoses.md#verdicts), or when no read this session can make would separate the causes left.
6. **Reproduce**, only when step 5 ended with causes that reads cannot separate and a non-production environment can show the symptom. Draft the plan as [Reproduction plans](../../shared/diagnoses.md#reproduction-plans) says, show it once and wait for an explicit yes. A no, or no such environment, leaves the check missing. Run its cleanup whatever it shows.
7. **Give the verdict** by the four checks, naming for each the evidence that holds it or what is missing. Then tell the user the cause, the verdict, the impact and the next step.
8. **Settle the ticket.** A run that began with one has it. From a symptom:
   - **Look for an existing ticket** that covers the issue: the product's tickets in the store, and the tracker bound to the product (`gh issue list --search`, or a work item query with `az boards query`), closed ones included. A likely one: show it and ask whether it is the same issue. A yes makes it this run's ticket, taken in with `/sdlc:intake` when it is not in the store.
   - **Nothing remains to do**, because it works as designed or is already fixed: file nothing. The report in chat, with its evidence, ends the run.
   - **It was not observed**, or could not be looked at: say so and ask whether to file it all the same.
   - **Work remains** (code to fix, data to repair, configuration to change, or a real issue whose cause is undetermined): draft a `bug` ticket (a `task` for a data repair or a configuration change) with the symptom, the expected behaviour, the impact, how to observe it, and acceptance criteria that say when it is resolved. The draft follows the [production evidence](../../shared/diagnoses.md#production-evidence) rule, and the diagnosis stays out of it: it is the comment. File it through `/sdlc:submit`, whose preview and yes decide the write, or as a local ticket by [`adoption.md`](../../shared/adoption.md) when no tracker is bound to the product. A no files nothing: the diagnosis stays in chat.
9. **Post the diagnosis**, unasked, whatever the verdict.
   - Write the comment as [The diagnosis comment](../../shared/diagnoses.md#the-diagnosis-comment) says, to a file in the system temp directory, naming the newest earlier diagnosis as the one it replaces.
   - Read it once more against the production evidence table, line by line, the details included. This is the only check before others read it.
   - Run `diagnosis post <reference> --body-file <path>` (with `--context`), then delete the file. A failed post: report its error and offer one retry of the same command; under `ship`, retry once.
   - Keep the run's scripts and non-production captures as [The record](../../shared/diagnoses.md#the-record) says.

## Under a ship run

- Only the connections the invocation or the ticket names are used, and none is inferred. With none named, work from the ticket, the code and its history: that can make a cause probable, never confirmed.
- Any touch of production, and a reproduction plan, is a hard stop: checkpoint, notify and wait, as `/sdlc:ship` Waiting says. A no there leaves the check missing and the run goes on with the rest.
- The framing, the environment and the hypotheses are decisions, not questions. The run posts its diagnosis and ends, whatever the verdict.

## Report

The cause and the verdict first. Then the evidence for each check or what is missing, the impact, the next step, and the diagnosis comment's URL (or the file it was kept in, or the post's error). Then what the ticket states that the evidence contradicts, for the user to correct (`/sdlc:submit`, or the file of a local ticket), the ticket filed or found, any reproduction with its writes and cleanup, connections that were missing, and every decision made under `ship`. For a ticket whose cause is in code, name `/sdlc:plan` as what follows.

## Invariants

- Diagnoses only: code, data and configuration stay as they were found, but for the writes and cleanup of an approved reproduction plan in a non-production environment.
- Names a cause only after the hypotheses were shown, and calls it confirmed only when all four checks hold on evidence observed this run. Where the symptom could not be looked at, the comment says so.
- On a ticket it did not file, writes only through `diagnosis post`, which adds the diagnosis comment, after a plan comment where the ticket has none: its state, labels, description and fields stay as they are.
- Reaches a live system only through `connection run`, production only with its read approval, and never writes there.
- Keeps nothing read from production but technical facts, in the comment, the ticket it files and their mirrors, and reads, prints or stores no secret.
- Runs its own method, calling no other plugin's skill.
