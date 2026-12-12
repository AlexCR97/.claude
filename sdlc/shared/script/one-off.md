# one-off

A script for one specific task, usually run once: fixing a batch of records, exporting one dataset for a meeting, replaying one failed message. It follows [`script.md`](../script.md); this doc adds what is particular to the kind.

| Axis             | Contract                                                                 |
| ---------------- | ------------------------------------------------------------------------ |
| Writes           | Any. A write is planned first and done only with `--apply`              |
| Interactive      | May prompt for a missing setting (`interactive=True`) and confirm a step |
| Resumable        | No                                                                       |
| Environment gate | `--apply`; on production also `--confirm-production`                     |
| Exit `OK`        | The task is done                                                         |

**Starts from** [`templates/command.py`](templates/command.py) when it writes, or [`templates/probe.py`](templates/probe.py) when it only reads.

**Where it goes**: the ticket's `artifacts/scripts/<name>/`, or without a ticket the environment's `scripts/` folder in the SDLC home. When it is needed a second time, offer to move it into the repository's scripts folder as the kind it turned out to be.

**Plan and apply**: the plan prints each change it would make, one line each, and a count; the apply makes them and says what it did.

**Verification**: lint and `--help`. It runs once, so offline tests are not written for it.
