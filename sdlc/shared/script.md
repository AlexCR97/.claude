# Scripts

The contract every script `/sdlc:script` writes shares, whatever its kind. Each kind adds its own contract in [`script/<kind>.md`](script/), and the files a script folder starts from are in [`script/templates/`](script/templates/). Terms mean what [`GLOSSARY.md`](../GLOSSARY.md) says; [ADR 0019](../docs/adr/0019-scripts-are-standalone-and-gated-by-apply.md) says why scripts work this way.

A script is **standalone**: a teammate runs it with `uv run` and a profile, without the sdlc plugin, and the agent runs it the same way. Nothing in a script folder imports from the plugin, reads the SDLC home or goes through a connection.

## Kinds

A kind is a contract along five axes. Every command declares its kind on the first line of its module docstring, `Kind: probe.`, which also opens its `--help`.

| Kind                                | Writes      | Interactive | Resumable | Environment gate                  | Exit `OK` means                     |
| ----------------------------------- | ----------- | ----------- | --------- | --------------------------------- | ----------------------------------- |
| [`one-off`](script/one-off.md)      | any         | may prompt  | no        | `--apply`, production confirmed   | the task is done                    |
| [`provision`](script/provision.md)  | idempotent  | no          | by re-run | `--apply`, production confirmed   | the target matches the desired state |
| [`teardown`](script/teardown.md)    | destructive | confirms    | by re-run | `--apply`, production confirmed   | what it owns is gone                |
| [`probe`](script/probe.md)          | none        | no          | no        | none                              | every gating check passed           |
| [`migrate`](script/migrate.md)      | idempotent  | no          | checkpoint | `--apply`, production confirmed  | every batch is done                 |
| [`reconcile`](script/reconcile.md)  | optional    | no          | by re-run | `--apply` to fix, production confirmed | no drift, or every drift fixed  |
| [`report`](script/report.md)        | none        | no          | no        | none                              | the output is written               |
| [`wizard`](script/wizard.md)        | any         | yes         | by re-run | the human drives every step       | every stage is done                 |

`load` (load, stress, spike and soak testing) is a planned kind left out for now.

## Language

Python by default: one file per command, its dependencies declared inline ([PEP 723](https://peps.python.org/pep-0723/)), run with `uv run <command>.py`. Suggest another language, with a one-line reason, only when the job clearly favours it: a C# file-based app or TypeScript to reuse the repository's own types, PowerShell to orchestrate CLIs on Windows or Azure. The user can always choose. Only the Python template ships; in another language, write from the kind's contract and this doc as a checklist, keeping every rule below.

## Configuration

Every setting is declared once, in the command's option table: `Option(name, prompt, env=..., secret=..., default=..., required=...)`. A setting without `env` is a structured one, read from `profile.json` only, and has no flag.

**`--profile <environment>[/<scope>]`** is always required. The environment is the first segment, named like the sdlc environment it acts on, and it decides the banner and the production guard. Each segment is a plain folder name under `profiles/`.

**Resolution**, first match wins:

1. The command-line flag, `--<name>`. A secret has none.
2. The process environment.
3. The profile's `.env` files, the scope's over the environment's: `profiles/<environment>/<scope>/.env`, then `profiles/<environment>/.env`.
4. The profile's `profile.json` files, the scope's over the environment's.
5. The option's default.
6. A prompt, only for a command built with `interactive=True` and run on a terminal. Any other command stops with `USAGE` and names each missing variable.

**Stopping before anything is sent**: a missing required setting, a key in `profile.json` no option declares, and a `<PLACEHOLDER>` left anywhere in a setting's value (nested JSON included) each stop the run with `USAGE`. When `profile.json` has structure beyond flat values, ship a JSON Schema for it under `schemas/`, declare `jsonschema` in the command's inline dependencies, and validate the structured settings against it at the top of `main`, raising `UsageError` on a mismatch. The library stays standard-library only, so it carries no validator.

**What is committed**: only `profiles/.env.example` and `profiles/example/`. The folder's `.gitignore` ignores everything else under `profiles/`, with a comment saying the profiles hold credentials.

## Safety

- **Plan first.** A command that writes plans by default: it reads, works out every change and prints it, and writes nothing. It writes only with `--apply`.
- **Production.** An environment is production unless its name proves otherwise: a segment (split on `-`, `_` and `.`) of `prod` or `production` makes it production, and only a recognised non-production segment (`dev`, `qa`, `test`, `staging`, `local`, `preprod` and the rest of sdlc's list) makes it not. `PRODUCTION=true`, in the shell or the profile's `.env`, forces production on; nothing forces it off. `--apply` on production also needs `--confirm-production`, or the run ends `REFUSED`.
- **The banner.** The first line of every run is `Profile: <profile> (production|non-production); mode: plan|apply|read|guided`.
- **Secrets** have no flag and are masked as `***` in everything the command prints, stdout and stderr, error bodies included. A secret learned during the run (a wizard's hidden answer) is masked from then on. Values under 4 characters are not masked, so plain words stay readable. A child process that inherits the streams writes past the mask: run it with its output captured, and print that.
- **No header.** Scripts carry no `# effect` or `# cost` header: the kind, `--apply` and the profile say what a run may do. Scouts and proof scripts keep the header ([`artifacts.md`](artifacts.md)).
- **A confirmation** before an irreversible step is `context.confirm(question)`: anything but yes ends the run `ABORTED`.

## Exit codes

Every run ends with one line, `Result: <NAME> (exit <n>): <detail>`, and exits with that code. The script's README carries this table.

| Name          | Code | Meaning                                                           |
| ------------- | ---- | ----------------------------------------------------------------- |
| `OK`          | 0    | Done, or every gating check passed                                |
| `FAILED`      | 1    | A check failed, or the operation failed partway                   |
| `USAGE`       | 2    | Bad flags, a missing setting, a placeholder, an unknown profile key |
| `UNREACHABLE` | 3    | Could not check or act (network, auth, timeout): inconclusive     |
| `REFUSED`     | 4    | The production guard stopped it                                   |
| `ABORTED`     | 130  | The user declined or pressed Ctrl-C                               |

A connection, timeout or name-resolution error the command lets escape ends `UNREACHABLE`; an HTTP error status means the target answered, and ends `FAILED`, as any other error does, with its message. A bad command line ends `USAGE` with a `Result:` line too.

## Checks

The check model is a probe's ([`script/probe.md`](script/probe.md)), and any command may use it.

- A **check** has an id, a group, an optional label and item, what it observed, what it expected and how long it took. `context.probe.check(id, run, group=..., expected=..., needs=[...])` runs it. Without `expected`, a truthy observation passes; a callable `expected` is a predicate, shown in the report and the evidence by its function's name, or as `a predicate` for a lambda, so name the function when what it expects matters to the reader. A check that raises `CheckFailed` fails with that message.
- **Statuses**: `PASS`; `FAIL`, including an HTTP error status the check let escape; `WARN`, a failure of a check marked `severity="warn"`, which does not fail the run; `ERROR`, the check could not run; `SKIPPED`, a check it `needs` did not pass.
- **Gating or info**: a check with `gating=False` only describes, and never changes the result.
- **Preconditions**: a check with `precondition=True` that does not pass stops the run `UNREACHABLE`.
- **Retries**: an `ERROR` is retried twice, half a second apart; a `FAIL` never is.
- **Waiting**: `wait_until(condition, timeout=..., interval=...)` polls one fact until it holds, failing the check at the deadline; `--wait <seconds>` reruns the whole probe until it passes, every `--wait-interval` seconds.
- **Selecting**: `--only <id|group>` and `--item <item>`, each repeatable, run a subset.
- **Output**: a table of every check, a verdict per group (`FAIL` over `ERROR` over `SKIPPED` over `PASS`, from its gating checks, or its info checks when it has no other), the `Result:` line, and with `--json <path>` an evidence file of the profile, the result, the group verdicts and every check. `--json` alone writes the evidence to stdout and everything else to stderr.
- **The result**: `OK` when every gating check passed (`WARN` allowed), else `FAILED` when any gating check failed, else `UNREACHABLE`: an `ERROR`, or a gating check `SKIPPED` because its need did not pass or was not selected, proves nothing. A run with no check `FAILED`.

## Where scripts go

- **The repository**: with a ticket, the worktree the plan's Workspace lists; without one, the current directory's repository. Across several repositories, the one that owns the system the script acts on; ask when that is unclear.
- **The scripts folder**: detect an existing one (`scripts/`, `script/`, `tools/`, `hack/`, `ops/`, `bin/`) and match its layout and naming. With none, propose `scripts/<name>/` and ask before creating it.
- **By kind**: a `one-off` goes to the ticket's `artifacts/scripts/<name>/`, or without a ticket to the environment's `scripts/` folder in the SDLC home, as a proof without a ticket does. Every other kind goes to the repository's scripts folder. The user can override either way.
- **Scripts are updatable**: the artifacts append-only rule does not apply to `artifacts/scripts/`.
- **Accepted risk**: `/sdlc:export` zips whole ticket directories, so a profile `.env` under a ticket's `artifacts/scripts/` leaves with an export.

## Folder layout

```
scripts/<kebab-name>/
  <verb_noun>.py        one file per command, each with its own kind
  _scriptlib.py         the shared library
  README.md
  .gitignore            profiles/* except the examples, with a comment saying why
  profiles/.env.example
  profiles/example/<scope>/{profile.json, .env.example}   only with a scope level
  schemas/              only when profile JSON has structure
  tests/                only for writers whose logic is not trivial
```

- A folder holds one or more commands that share a library and profiles. A `provision` comes with the offer of a sibling `teardown` when its changes can be undone.
- **`_scriptlib.py`** is copied from [`script/templates/_scriptlib.py`](script/templates/_scriptlib.py): profile loading, the guard, masking, the exit enum, plan and apply, the check model, `wait_until` and the wizard UI, in the standard library only; each command declares its own dependencies. It carries `LIB_VERSION`, and developers may edit it. A refresh compares it with the plugin's current library, points out what looks like a local edit, shows the diff and applies only what the user accepts.
- **The commands** start from [`command.py`](script/templates/command.py) (a writer), [`probe.py`](script/templates/probe.py) or [`wizard.py`](script/templates/wizard.py).
- **Lint and types**: `uvx ruff check --fix`, `uvx ruff format` and `uvx ty check --extra-search-path . .`, with the repository's config, or a `ruff.toml` and `ty.toml` of the folder's own.

## README

The folder's README, in this order:

1. An intro with a quick start: the one command most people run.
2. Prerequisites: `uv`, and what each command reaches.
3. Profiles: the levels, where each setting goes, how to copy the example, and the exit code table.
4. Commands and parameters: each command and how to invoke it, its flags in a table; with several commands, each links to its own section.
5. One section per command (what it does, how to invoke it, its parameters), only when there are several.
6. Development and testing: lint, types and tests.

When the repository's scripts folder has a README index, add the new folder to it.

## Running a script

The agent runs a script with its profile, `uv run <command>.py --profile <environment>[/<scope>] [flags]`, and never opens a profile's `.env`; the script masks its own secrets. Before a script's first run, read it to confirm it honours `--apply`. The connections rule's exception for script profiles is in [`connections.md`](connections.md).

| Run                                       | Gate                                                                                        |
| ----------------------------------------- | ------------------------------------------------------------------------------------------- |
| No `--apply`, non-production profile      | Runs unprompted: every plan, probe and report                                               |
| `--apply`                                 | The user's yes to that exact command, every time                                            |
| A production profile                      | A read approval first; `--apply` there also needs the user's own message asking for the write, and `--confirm-production` |

A `wizard` runs in the user's terminal, and the agent never answers its prompts. A long `migrate`, `reconcile` or `provision` runs in the background, under the same gate. Under a [ship run](conventions.md#ship-runs), `--apply` outside `local` is a hard stop.

## Verifying before hand-off

| Kind                                            | Verification                                                                                  |
| ----------------------------------------------- | --------------------------------------------------------------------------------------------- |
| Every kind                                      | Lint, types and `--help`, plus a plan run against a non-production profile when one is filled in; otherwise say it could not |
| `provision`, `migrate`, `reconcile`, `teardown` | Also offline tests with fake transports when the plan or diff logic is not trivial            |
| `wizard`                                        | A static trace of each stage, never an end-to-end run                                         |
| `one-off`                                       | Lint and `--help` only                                                                        |
