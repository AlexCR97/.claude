# teardown

The inverse of a provision: removes what a provision or a proof created, and nothing else. It follows [`script.md`](../script.md); this doc adds what is particular to the kind.

| Axis             | Contract                                                                  |
| ---------------- | ------------------------------------------------------------------------- |
| Writes           | Destructive, limited to what it can show it owns                          |
| Interactive      | Confirms with `context.confirm` before the first delete                   |
| Resumable        | By re-running: what is already gone is skipped                            |
| Environment gate | `--apply`; on production also `--confirm-production`                      |
| Exit `OK`        | What it owns is gone                                                      |

**Starts from** [`templates/command.py`](templates/command.py), usually as a sibling of the provision it undoes, sharing its settings and profile.

**Ownership**: delete only what it can identify as its own, by the provision's ids, a tag or a name prefix the profile sets. Never a wildcard over a whole collection.

**Plan and apply**: the plan lists each item it would delete and a count; the apply confirms once, deletes, and says what was removed and what was already gone. A declined confirmation ends `ABORTED` with nothing deleted.

**In a proof**: a proof plan's cleanup may call a teardown command, under that plan's approval ([`proofs.md`](../proofs.md)).

**Verification**: lint, types, `--help` and a plan run against a non-production profile, plus offline tests with a fake transport when choosing what it owns is not trivial.
