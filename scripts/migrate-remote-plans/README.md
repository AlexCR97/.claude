# migrate-remote-plans

Publishes each remote ticket's local plan as its `sdlc-plan` comment, once per ticket, so the plan lives upstream ([ADR 0021](../../sdlc/docs/adr/0021-a-remote-ticket-lives-upstream.md)). Run it on every machine that has an SDLC home, after installing an sdlc that has `plan publish`, until it reports no drift. Then delete this folder.

Unlike other scripts ([`script.md`](../../sdlc/shared/script.md)), it reads the SDLC home and runs the sdlc plugin's `sdlc.py`. That is deliberate: the SDLC home is the system it migrates, and `plan publish` is the only writer of a plan comment.

```powershell
uv run scripts/migrate-remote-plans/publish_remote_plans.py --profile local
```

That run only plans: it lists each ticket it would publish and writes nothing. Add `--apply` to publish.

## Prerequisites

- `uv`.
- An installed sdlc plugin whose `sdlc.py` has `plan publish`, and `gh` and `az` signed in as for any sdlc skill: the script reads and writes the trackers through that `sdlc.py`.

## Profiles

One level, the environment: `local`, the SDLC home on this machine. Every setting has a default, so `profiles/local/` can be absent. To change one, copy `profiles/.env.example` to `profiles/local/.env` and keep only the lines you change.

| Setting       | Variable     | Default                                                       |
| ------------- | ------------ | ------------------------------------------------------------- |
| `--sdlc-home` | `SDLC_HOME`  | `~/.sdlc`                                                     |
| `--sdlc-cli`  | `SDLC_CLI`   | `~/.claude/plugins/marketplaces/alexcr97/sdlc/shared/sdlc.py` |
| `--json`      | `DRIFT_JSON` | none: the drift rows are only printed                         |

| Name          | Code | Meaning                                                           |
| ------------- | ---- | ----------------------------------------------------------------- |
| `OK`          | 0    | No drift, or every drift fixed                                    |
| `FAILED`      | 1    | Drift found without `--apply` (it counts the plans to publish and the mirrors to sync first), or a ticket could not be checked or published |
| `USAGE`       | 2    | Bad flags, a placeholder left in a setting, an unknown profile key |
| `UNREACHABLE` | 3    | No SDLC home, no `sdlc.py`, or one without `plan publish`         |
| `REFUSED`     | 4    | The production guard stopped it                                   |
| `ABORTED`     | 130  | The user pressed Ctrl-C                                           |

## Command

`publish_remote_plans.py` (reconcile) walks every GitHub and Azure DevOps ticket in the home that has a `plan.md`, and runs `sdlc.py fetch <ref> --check` on it.

| Drift       | When                                                                                | The fix with `--apply`                     |
| ----------- | ----------------------------------------------------------------------------------- | ------------------------------------------ |
| `missing`   | the mirror is current and holds no `sdlc-plan` comment                               | publish the plan                           |
| `different` | the mirror is behind upstream (`changed`, `plan_changed`, `never_mirrored`, `stale_mirror`) | `sdlc.py sync`, then publish if still missing |

Publishing folds the URLs of the ticket's `pulls.md` into the plan's `## Pull requests` section (or writes `None yet.`), drops this machine's paths from the Workspace (the Scan roots and Plain directories tables, and the Worktrees table's Path column), runs `sdlc.py plan publish`, which posts the comment, pins it on GitHub and mirrors it back into `plan.md`, and then deletes `pulls.md`. A ticket that fails is named and the rest still run; the run then ends `FAILED`, and a re-run retries it. A ticket another machine already published has a plan comment, so it shows no drift.

| Flag                   | Meaning                                      |
| ---------------------- | -------------------------------------------- |
| `--profile local`      | required                                     |
| `--apply`              | publish; without it, only the drift report   |
| `--confirm-production` | unused: `local` is not production            |
| `--sdlc-home`, `--sdlc-cli`, `--json` | the settings above            |

## Development

```powershell
uvx ruff check scripts/migrate-remote-plans
uvx ty check --extra-search-path scripts/migrate-remote-plans scripts/migrate-remote-plans
uvx --with pytest pytest scripts/migrate-remote-plans/tests -p no:cacheprovider
```

The tests run offline against a scratch home with a fake `sdlc.py`.
