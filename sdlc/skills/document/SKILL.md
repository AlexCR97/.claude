---
name: document
description: Brings the README of each project a change touched (a ticket's phase, or a set of paths) back in line with the code, touching only the sections the change affects. Use when asked to document the changes of a ticket or one of its phases.
argument-hint: "[<ticket reference> <phase> | <paths or projects> | all] [ship]"
---

# Document

Read the [runtime](../../shared/runtime.md) first. Resolve `{sdlc}` from this skill before using paths.

Bring the README of each project the change touched back in line with the code, and its domain docs when the change calls for them. Terms mean what `{sdlc}/GLOSSARY.md` says, and `{sdlc}/shared/companions.md` names the companion skill that updates domain docs and what happens without it. Run scripts as `python "{sdlc}/shared/sdlc.py" <verb>` (`python3` where that is the interpreter's name).

## Inputs

- `<ticket reference> <phase>` (also what `implement` hands over): resolve the ticket with `resolve <reference>`, adding `--context {namespace}[/{product}]` when the session has one. The scope is the files that phase changed: its steps' targets in `plan.md`, plus git reads in each worktree of the plan's Workspace section (the diff of the ticket branch against its base, and uncommitted changes).
- Paths or projects: exactly those.
- `all`, or a project that has no README yet: a whole-project pass.
- No argument: the projects with uncommitted or branch changes in the invocation directory; ask if that is unclear.
- `ship`: the [ship flag](../../shared/conventions.md#ship-runs), never part of the scope. `implement` passes it under a ship run, always with a ticket and a phase. Under it, what this skill would have asked about stays out of the README and is named in the report, and a section it adds is a decision.

## Outputs

Edits to the README of each project in scope: the README of the project or repository that changed, inside the worktree the change lives in, so the update lands in the same diff as the code. A change under a project with no README of its own goes to the repository's.

The repository's domain docs, its `GLOSSARY.md` and ADR directory, when the change brings a new term or a hard-to-reverse decision and the repository has either: the companion's domain-modeling skill updates them, as `companions.md` names it. Without the companion, or under `ship`, they are left as they are, and the report lists each term and decision so the developer can record them later with the skill `companions.md` names.

## How

- Read the changed code, then the README. Decide which sections the change makes wrong or incomplete (a new command, flag, setting, module, requirement or behaviour) and edit only those. Every other line stays byte-identical, including wording, wrapping and heading order you would have written differently.
- When the change brings a new term or a hard-to-reverse decision and the repository has a `GLOSSARY.md` or an ADR directory, run the companion's domain-modeling skill, as `companions.md` names it, on those terms and decisions only, when it is installed and not under `ship`, as Outputs says. It writes the domain docs; this skill writes the README.
- A change that nothing in the README covers gets the smallest addition under the section it belongs to; if no section fits, add one and say so.
- A change to a script folder `/sdlc:script` wrote keeps that folder's README in line with it, in the outline `{sdlc}/shared/script.md` gives: a new or changed command, flag, setting, profile level or exit code; and the scripts folder's README index, when it has one.
- A whole-project pass writes or rewrites the README from the code. The checklist is what a README covers: title, overview, terminology and domain logic where the code has any, architecture and how the parts connect, setup (prerequisites, tools, environment and configuration variables), how to run, debug and test, key or complex code, troubleshooting, references. Include what the project has and skip the rest; a heading with nothing under it does not belong.
- Read the code for every statement. Where it cannot tell (intent, an external system, a command you could not confirm), ask, or leave it out. Never paraphrase the ticket or plan as fact about the code.

## Report

Per README: what changed, section by section. Per domain doc: the terms and decisions recorded, or, when they were left as they are, each term and decision to record later. Then anything found undocumented or stale that you left alone because it is outside the scope.

## Invariants

- Write only after the offer from `implement` was accepted, the developer invoked this skill, or a ship run's `implement` ran it with `ship`, itself or through the implementer worker it handed the phase to; never as a side effect of another skill.
- Never commit, push or open a pull request.
- Change no source code, plan or ticket file; the READMEs, and the domain docs the companion skill updates, are the only files written.
- Make no claim the code does not support.
