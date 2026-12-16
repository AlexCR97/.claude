# provision

Upserts a target toward a desired state, so running it again changes nothing: creating users, seeding reference data, registering a webhook, granting a role. It follows [`script.md`](../script.md); this doc adds what is particular to the kind.

| Axis             | Contract                                                        |
| ---------------- | --------------------------------------------------------------- |
| Writes           | Idempotent upserts, never a delete of what it does not own      |
| Interactive      | No                                                              |
| Resumable        | By re-running: a second run picks up what the first did not do  |
| Environment gate | `--apply`; on production also `--confirm-production`            |
| Exit `OK`        | The target matches the desired state                            |

**Starts from** [`templates/command.py`](templates/command.py).

**The desired state** comes from the profile: per-environment values in `profile.json`, validated by a schema under `schemas/` when it has structure. Never hardcode an environment's values in the command.

**Plan and apply**: read the current state, diff it against the desired state, print one line per change (`create`, `update` with the old and new value, `unchanged` only as a count), then with `--apply` make the changes in that order. A plan with nothing to change ends `OK` with `nothing to change`.

**Partial failure**: stop at the first failed write and end `FAILED`, naming what was written and what was not; a re-run finishes the rest.

**Teardown**: when its changes can be undone, offer a sibling [`teardown`](teardown.md) command in the same folder that removes exactly what this one creates.

**Verification**: lint, types, `--help` and a plan run against a non-production profile, plus offline tests with a fake transport when the diff is not trivial.
