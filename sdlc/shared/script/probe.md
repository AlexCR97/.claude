# probe

Asserts that things exist or are live: a deployment answers, a user has a role, every tenant's table holds its rows. Several checks per run, one verdict per group. It follows [`script.md`](../script.md), whose Checks section is the probe model; this doc adds what is particular to the kind.

| Axis             | Contract                                                  |
| ---------------- | --------------------------------------------------------- |
| Writes           | None                                                      |
| Interactive      | No                                                        |
| Resumable        | No: a run is cheap, `--wait` reruns it                    |
| Environment gate | None: a probe runs unprompted on a non-production profile |
| Exit `OK`        | Every gating check passed                                 |

**Starts from** [`templates/probe.py`](templates/probe.py). `main` adds checks to `context.probe` and returns `context.probe.finish()`.

**Writing checks**:

- One check per fact, with a stable kebab-case id; a group per claim the probe proves, so its verdicts map onto `/sdlc:prove` claims (`PASS` proved, `FAIL` disproved, `ERROR` inconclusive).
- Expected values come from the profile's `profile.json`, per item, never hardcoded, so one probe serves every environment. Fan out over the items with one check each and `item=` set, so `--item` can select one.
- Reachability goes first, as a `precondition=True` check, so an unreachable target ends the run `UNREACHABLE` instead of a page of `ERROR`s.
- A check that needs another's value names it in `needs` and reads it from the result `check` returned (`.value`).
- A fact that settles on its own (a job finishing) waits with `wait_until` inside its check; a probe run right after a deploy takes `--wait`.
- A check that only describes takes `gating=False`; a known, accepted gap takes `severity="warn"`.

**Evidence**: `--json <path>` writes every check, its status, observed and expected values and duration, and `--json` alone writes them to stdout; `/sdlc:prove` cites that file as a claim's evidence. An HTTP error status a check lets escape fails it; a connection error is retried as `ERROR`.

**Verification**: lint, types, `--help` and a run against a non-production profile when one is filled in.
