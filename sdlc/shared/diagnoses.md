# Diagnoses

What a diagnosis is, when its cause counts as confirmed, and how it is posted. `/sdlc:troubleshoot` writes diagnoses. Terms mean what [`GLOSSARY.md`](../GLOSSARY.md) says; the decisions are in [ADR 0025](../docs/adr/0025-troubleshooting-observes-before-it-reproduces.md).

A **diagnosis** says what causes an issue, how sure that is, and the live evidence it rests on. It ends there: the fix is another skill's work.

## Verdicts

| Verdict          | Means                                                                                            |
| ---------------- | ------------------------------------------------------------------------------------------------ |
| **Confirmed**    | All four checks below hold for the cause.                                                        |
| **Probable**     | One cause fits the evidence better than its rivals, and at least one check is missing.           |
| **Undetermined** | No cause stands out: several still fit, or the evidence to separate them could not be reached.   |

A cause is **confirmed** by four checks, each resting on evidence observed this run:

1. **Mechanism seen.** Live data shows the cause at work on an affected case, step by step to the symptom. Code that could produce the symptom is a hypothesis until live data shows it did.
2. **Two sources agree.** Two independent sources show it, such as a log and the record it wrote. Two reads of one store are one source.
3. **Contrast.** A comparable case that works lacks the cause. Where every case fails, the contrast is the time before the problem began, or another environment that works.
4. **Rivals ruled out.** Every other hypothesis that fits the symptom was contradicted by evidence, not only judged less likely.

Any verdict but confirmed names each check that is missing and what would settle it: a connection to add, an access to grant, a reproduction, an occurrence to wait for. The verdict is one of these three words, never a percentage.

## Reproduction plans

A reproduction runs only when reads cannot separate the causes left, and only in a non-production environment. It runs under a **reproduction plan**: what a proof plan holds ([`proofs.md`](proofs.md#proof-plans)), with the hypotheses in place of the claims, each with the result that would rule it out. Its rules are a proof plan's too: one yes covers exactly the plan, a deviation stops and asks again, a write whose outcome is lost is read back and never made again, cleanup runs whatever happens, and writes go through the environment's proof identity where it has one. The environment's instructions say which writes are off limits.

## Production evidence

A diagnosis comment, and a ticket `/sdlc:troubleshoot` files, are read by everyone who can read the tracker, which on a public repository is everyone. From production they hold **technical facts only**:

| May appear                                                                                                                          | Never appears                                                                                                                     |
| ----------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| counts and durations, timestamps, statuses and state names, error types and messages, versions, opaque IDs (a GUID, a run or trace ID) | personal data (a name, an email, an address), business values (an amount, a customer's or tenant's name), raw rows or documents, secrets |

- **Error text is trimmed** of any value from the right column it quotes: `duplicate key for {email}`.
- **An ID that names someone** (an email used as a key, a tenant slug) belongs in the right column. Describe it instead: "one of the 12 affected tenants".
- **A fact that cannot be told without the right column** is described in words, and the details stay in the chat.

Evidence from a non-production environment follows the same table for personal data and secrets. On a public repository, a system, connection or organization is named by what it is ("the export service's database"), unless the ticket or the repository already names it.

## The diagnosis comment

Each run that has a ticket, from the start or by the end, is posted on it as one comment, whatever its verdict. It is written for whoever fixes the issue, who reads the cause first and the evidence next:

````markdown
sdlc-diagnosis `2026-12-29T10-00-00Z`

✅ **Confirmed** — The nightly export skips every tenant whose region is empty, because the region filter drops empty values.

**Observed in** production, api@8b6f2655 · **Replaces** the diagnosis of 2026-12-27T09-12-44Z

**Evidence**

- **Mechanism:** run `7f3c…` of 2026-12-28 02:00 UTC logs `filtered 12 of 40` and writes 28 files.
- **Second source:** the 12 tenants with no file are the 12 whose region is empty in the database.
- **Contrast:** the 28 exported tenants all have a region, and the 12 exported daily until 2026-12-20, when v4.2 added the filter.
- **Rivals ruled out:** a timeout (the longest run took 40 s of 300 s) and missing permissions (no 403 in 14 days).

**Impact:** 12 of 40 tenants, no export since 2026-12-20. The missed files can be produced by a rerun.

**Next step:** treat an empty region as the default region in the filter, then rerun the missed exports.

**Cause in:** api@8b6f2655 `src/Export/RegionFilter.cs`

<details>
<summary>Details</summary>

{the hypotheses in the order they were ranked, each with what ruled it out or left it standing; the checks run, each with its environment and what it read; any reproduction, its writes and cleanup}

</details>
````

- **The marker** is the comment's whole first line: ``sdlc-diagnosis `{YYYY-MM-DDTHH-MM-SSZ}` ``, the UTC time the run started. A comment whose first line does not match is not a diagnosis.
- **The verdict line** holds the verdict (`✅ Confirmed`, `⚠️ Probable`, `⬜ Undetermined`), then the cause in one sentence, or, undetermined, what is known about the symptom.
- **Observed in** names the environment and the commit running there (`{repository}@{short sha}`), marked `(assumed)` when it was not read from the deployment. **Replaces** names the newest earlier diagnosis on the ticket, and is left out when there is none.
- **Evidence** has one line per check of [Verdicts](#verdicts), each with the deciding fact. Any verdict but confirmed adds a **Missing** line per check that does not hold, with what would settle it.
- **Impact** is who and how much is affected, and since when. **Next step** is the one action to take: a fix, a data repair, a configuration change, or the check that would settle the cause.
- **Cause in** names the commit and the files that hold the cause, one `{repository}@{short sha}` per repository, since `/sdlc:plan` compares those files with the default branch. The commit is one the repository holds. A cause outside the code names what holds it, such as a configuration, a data set or a release step: `**Cause in:** the reset of the dev branch, not code`. An issue that works as designed or is already fixed says `**Cause in:** nothing to fix`.
- **About 200 words above the details.** On Azure DevOps `diagnosis post` turns the details block into a `#### Details` heading.
- **Posted once, never edited.** A later run posts its own comment, and the newest diagnosis is the one that counts.

## Planning from a diagnosis

A `bug` ticket's newest diagnosis, the greatest name in `diagnoses/`, decides whether its plan opens with the investigation phase (reproduce the bug and find its cause, [`types.md`](types.md)):

- **Confirmed, and still true of the code**: no investigation phase. The plan opens at the fix phase, whose first slice is the failing regression test, and that phase names the diagnosis it rests on. Still true means that every file under **Cause in** is unchanged since the diagnosed commit, by three reads in each repository: `git cat-file -e {commit}:{file}` finds each file, since a mistyped path never differs; `git ls-remote origin {default branch}` answers the same commit as `git rev-parse origin/{default branch}`, so the clone is not behind; and `git diff --quiet {commit} origin/{default branch} -- {files}` exits 0. A cause outside the code has no file to compare and stands.
- **Confirmed, with nothing to fix**: there is nothing to plan. Say so, and ask whether to plan all the same; under `ship`, that is a question the run cannot settle: stop and report it.
- **Confirmed, but the files changed**, or one of those reads could not answer: the cause counts as probable. A clone that is behind is said first, so the developer can fetch it and keep the shorter plan.
- **Probable or undetermined**: the investigation phase stays and starts from the diagnosis: its leading cause first, its missing checks next, and what it ruled out left ruled out.
- **None**: the investigation phase as `types.md` says. `/sdlc:troubleshoot` can find the cause first, when the bug shows in a live system.

## The record

- **On the ticket**: `python "${CLAUDE_PLUGIN_ROOT}/shared/sdlc.py" diagnosis post <ref> --body-file <path>` (adding `--context` when the session has one) posts the comment and mirrors it into the ticket's `diagnoses/`, where only `fetch` writes a remote ticket's. On a local ticket it writes the same body, without the marker line, to `diagnoses/{YYYY-MM-DDTHH-MM-SSZ}.md`. The body file goes in the system temp directory and is deleted once posted; a failed post leaves it, to post again with the same command.
- **Under `artifacts/diagnoses/{YYYY-MM-DDTHH-MM-SSZ}/`**, once the run has a ticket: its scripts and the output captured from non-production environments, as [`artifacts.md`](artifacts.md) says. Until then they stay in the session's scratchpad.
- **A production result** is kept nowhere: only the technical facts above stay, in the comment, the ticket a run files and their mirrors.
