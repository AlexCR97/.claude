---
name: script
description: Writes, updates or adopts a reusable, environment-configurable script of a named kind (one-off, provision, teardown, probe, migrate, reconcile, report or wizard), standalone and profile-driven, that plans before it writes and writes only with --apply. Use when asked to write, update or adopt a reusable or environment-configurable script, or when a plan step's target is a script folder; not for a one-line command or a scout.
argument-hint: "[create | update | adopt] [<kind>] [<ticket reference> | <what the script does>] [ship]"
---

# Script

Read the [runtime](../../shared/runtime.md) first. Resolve `{sdlc}` from this skill before using paths.

Write a script folder that a teammate can run with `uv run` and a profile, without the plugin, and the agent can run under the same gate. The contract every kind shares is `{sdlc}/shared/script.md`; each kind's own contract is `{sdlc}/shared/script/<kind>.md`; the files a folder starts from are in `{sdlc}/shared/script/templates/`. Terms mean what `{sdlc}/GLOSSARY.md` says. Run sdlc scripts as `python "{sdlc}/shared/sdlc.py" <verb>` (`python3` where that is the interpreter's name).

## Inputs

- **The mode**: `create` (the default), `update` (add a command or a check, change settings, refresh the library) or `adopt` (bring an existing script under the contract, only when asked).
- **The kind**, when named. Otherwise decide it from what the script must do, by the axes in `script.md`; a folder may hold commands of several kinds.
- **The ticket**, optional: a reference, resolved with `resolve <reference>` (adding `--context {namespace}[/{product}]` when the session has one), or the ticket `implement` hands over with its step. Without one, the request itself is the scope.
- **`ship`**: the [ship flag](../../shared/conventions.md#ship-runs). It waives the scope confirmation: every choice it would ask is written as a decision. Running `--apply` outside `local` stays a hard stop.

## Steps

1. **Read first.** The ticket's mirror and plan step when there is one; the target repository's scripts folder, its README index and an existing script there to match; the existing profiles (their names and keys, never a `.env`'s values); and the specs of the surface the script acts on (`surface list`). Never ask what reading settles.
2. **Choose the language.** Python, unless the job clearly favours another, as `script.md` says: suggest it with a one-line reason and let the user choose.
3. **Choose where it goes**, as `script.md`'s "Where scripts go" says: the repository, the scripts folder (detected, or `scripts/<name>/` proposed and asked before it is created), and by kind the repository or the ticket's `artifacts/scripts/<name>/`.
4. **Show one scope summary and ask once**: each command with its name and kind; the settings table (name, environment variable, secret or not, default, required); the profile levels (`<environment>` or `<environment>/<scope>`); what each command reads and writes, and on which surface; the destination; and the language with its reason. A `provision` whose changes can be undone comes with the offer of a sibling `teardown`. Nothing is written before the yes. Under `ship`, show it and go on, each choice a decision.
5. **Author** from the templates, by the kind's doc:
   - Copy `_scriptlib.py` unchanged. Write each command from `command.py`, `probe.py` or `wizard.py`, with `Kind: <kind>.` on its docstring's first line and every setting in its option table.
   - Write `profiles/.env.example` (every variable, a `<PLACEHOLDER>` for each value), `profiles/example/` when there is a scope level, and `schemas/` when `profile.json` has structure.
   - Write the `.gitignore` (everything under `profiles/` but the examples, with a comment that profiles hold credentials) and the README in the outline `script.md` gives. Add the folder to the scripts folder's README index when there is one.
   - Write `tests/` for a writer whose plan or diff logic is not trivial, with a fake transport, so they run offline.
6. **Verify**, as `script.md`'s table says for the kind: lint, types and `--help` for every command; a plan run against a non-production profile when one is filled in, under the gate below, or say it could not; the offline tests; a static trace for a wizard. A failure is fixed and verified again; one still failing after a fix is reported, not hidden.
7. **Hand off** with the exact command to run, its profile, what it will do, and the gate it falls under. A wizard's command is for the user's terminal.

## Running a script

Run a script only as `uv run <command>.py --profile <profile> [flags]`, after reading it to confirm it honours `--apply`, and never open a profile's `.env`. The gate is `script.md`'s:

- No `--apply`, on a non-production profile: run it unprompted.
- `--apply`: ask for a yes to that exact command, every time.
- A production profile: a read approval first; `--apply` there only when the user's own message asks for that write, and with `--confirm-production`.

A wizard is the user's to run. A long `migrate`, `reconcile` or `provision` runs in the background.

## Update and adopt

- **Update** reads the folder first and keeps its layout and conventions. A new command or check follows steps 4 to 7 for what changes. **Refreshing the library**: compare the folder's `_scriptlib.py` with the template's (`LIB_VERSION` first), point out what looks like a local edit, show the diff, and apply only the hunks the user accepts; under `ship`, apply none and list the diff as a decision.
- **Promoting a scout**: when a scout written for a ticket (`artifacts/`) is needed again, offer once to promote it into a `probe` or `report` command; on a yes, adopt it as below into the repository's scripts folder, leaving the scout and its captures where they are.
- **Adopt** brings an existing script under the contract only when asked: map what it does onto a kind, list each gap against `script.md` (option table, `--profile`, plan and `--apply`, the production guard, masking, the exit enum and the `Result:` line), and close the gaps the user accepts, keeping its behaviour.

## Report

The folder and each command with its kind; the files written; each verification and its result, and what could not be verified; the exact command to run next and its gate; with a ticket, the decisions made.

## Invariants

- Never opens, prints or asks for a secret, and never reads a `.env`'s values: a script reads its own profile.
- Never runs `--apply` without a yes to that exact command; never against production unless the user's own message asks for that write; never under `ship` outside `local`.
- Never runs a wizard or answers its prompts.
- Writes only inside the script folder, the scripts folder's README index, and the ticket's `artifacts/`; never commits, pushes or opens a pull request.
- A written script imports nothing from the plugin and needs no sdlc install to run.
