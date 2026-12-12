# migrate

Transforms or backfills data in batches and can stop and resume: rewriting a column's format, copying records to a new store, moving tenants one at a time. A staged rollout is a migrate whose batches are environments or tenants, with a gate between them. It follows [`script.md`](../script.md); this doc adds what is particular to the kind.

| Axis             | Contract                                                         |
| ---------------- | ---------------------------------------------------------------- |
| Writes           | Idempotent per item: migrating an item twice leaves it the same  |
| Interactive      | No; a gate between stages is a `context.confirm`                 |
| Resumable        | From a checkpoint file                                           |
| Environment gate | `--apply`; on production also `--confirm-production`             |
| Exit `OK`        | Every batch is done                                              |

**Starts from** [`templates/command.py`](templates/command.py).

**Batches**: `--batch-size` (a setting with a default) bounds each batch; the plan prints how many items and batches there are and the first few items, without writing.

**Checkpoint**: after each batch, the apply records progress in `profiles/<profile>/.checkpoint/<command>.json`, gitignored with the profile: the last item done, the counts done and failed, and the time. A run with a checkpoint resumes after it and says so on its second line; `--restart` ignores it. A finished run deletes its checkpoint.

**Failures**: an item that fails is logged with its id and the run goes on to the end of its batch, then stops `FAILED`; a re-run retries from the checkpoint. A batch never half-commits where the store supports transactions.

**Verification**: lint, types, `--help` and a plan run against a non-production profile, plus offline tests of the transform and the resume with a fake store. A long apply runs in the background, under the gate.
