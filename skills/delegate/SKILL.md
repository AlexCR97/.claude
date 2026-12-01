---
name: delegate
description: Hands a task to the installed skill that fits best. Use before doing a task by hand, or when the running skill does not fit it. Scans enabled plugin, personal and project skills, prefers a plugin already used in the conversation, asks which when several fit, and proposes next steps when none does.
argument-hint: "[task]"
allowed-tools: Bash(python *list_skills.py:*)
---

Finds the installed skill that suits a task and hands the task to it. A script lists the skills; this file decides which one fits and who chooses between equals. Skip it for a task that clearly needs no skill, such as a quick question.

End state: the task handed to exactly one skill, or the exact command to type when that skill is user-only, or a stated decision to go without a skill. Nothing else is done.

## Parameters

- **`[task]`** — what to do, in the user's words. Defaults to the user's latest request in the conversation. Ask for one when the conversation holds none.

## Ground rules

1. **Hand over, then stop.** After the handoff, do none of the task and do not orchestrate the skill.
2. **Scan with the script only.** Never read `SKILL.md` files to choose a skill; the descriptions decide.
3. **Never choose between equals silently.** Step 4 asks the user.
4. **Never start a user-only skill.** Give its command to the user instead.
5. **Never start the task yourself while nothing is settled.** In Step 6 the user chooses before any work begins.
6. **Report the scan's limits.** Report that skills the harness bundles and skills synced from claude.ai are not scanned whenever you report that nothing matched.

## Execution Steps

### Step 1 — Resolve the task

Use `[task]`. When absent, use the user's latest request in the conversation. When the conversation holds none, ask what to delegate and stop until answered.

### Step 2 — Scan the installed skills

```bash
python -I "{path-to-skill}/list_skills.py"
```

The output is a JSON array. Each item holds `plugin` (empty for a personal or project skill), `name`, `description`, `user_only` and `path`. Drop `delegate` itself.

A failed script stops the run: report its error.

### Step 3 — Match

Compare the task with every description. Each skill that plausibly fits is a match.

- **None:** go to Step 6.
- **One:** go to Step 5.
- **Several:** go to Step 4.

### Step 4 — Break the tie

1. List the skills that already ran in this conversation: a `Skill` call, or a loaded-skill message headed by a `<command-name>` tag. A skill that a session hook injected did not run.
2. Keep the matches that belong to a plugin with a skill that ran, plus each personal or project match that ran itself.
3. When exactly one match remains, go to Step 5 with it.
4. Otherwise ask with `AskUserQuestion` about the kept matches, or about all matches when none was kept. Offer up to four options, one per skill, labelled `plugin:name` (or `name`) with its one-line description and a "user-only" note where it applies. When more than four match, offer the best three. Wait for the answer.
   - **A scanned skill:** go to Step 5 with it. An "Other" answer counts when it names a scanned skill.
   - **Anything else:** report that nothing was delegated and stop.

### Step 5 — Hand over

Print one line: `Delegating to {plugin:name} — {reason}`, where the reason is a short clause on why it fits.

- **Model-invocable:** call the `Skill` tool with the chosen skill and the task as its arguments. Then stop.
- **`user_only`:** print the command to type, `/{plugin:name} {task}`. Then stop.

### Step 6 — Report that nothing matched

Report to the user that no installed skill fits the task. Name what was scanned (the count per plugin, personal skills and project skills) and the limit in ground rule 6.

Ask with `AskUserQuestion` and wait for the answer:

- **Do it directly (Recommended):** continue the task without a skill.
- **Create a skill for it:** offer only when the task looks like one that will recur. Hand the purpose to the `skill-new` skill through Step 5. When it is not installed, say so.
- **Stop:** end the run.
