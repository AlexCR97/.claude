# reconcile

Compares a source of truth with a target and reports the drift, then fixes it with `--apply`: users in a directory against roles in an app, a config repository against live settings. It follows [`script.md`](../script.md); this doc adds what is particular to the kind.

| Axis             | Contract                                                                 |
| ---------------- | ------------------------------------------------------------------------ |
| Writes           | Optional: none without `--apply`, the fixes with it                      |
| Interactive      | No                                                                       |
| Resumable        | By re-running: a fixed drift no longer shows                             |
| Environment gate | `--apply`; on production also `--confirm-production`                    |
| Exit `OK`        | No drift, or every drift fixed                                           |

**Starts from** [`templates/command.py`](templates/command.py).

**The drift report** is a table with one row per difference: the key, the kind of drift (`missing` in the target, `extra` in the target, `different`), the source's value and the target's. A summary line counts each kind. `--json <path>` writes the same rows.

**Exit without `--apply`**: `OK` with no drift; `FAILED` when there is drift, so a scheduled run alerts. With `--apply`, `OK` once every drift is fixed.

**Fixing `extra`**: removing what the source does not list is destructive. Fix it only when a `--prune` flag says so, and confirm before the first removal.

**Verification**: lint, types, `--help` and a report run against a non-production profile, plus offline tests of the comparison with fake sources.
