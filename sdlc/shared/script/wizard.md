# wizard

Guides a human through a manual procedure, one stage at a time: steps only they can take in a third-party dashboard, values they copy back, secrets they paste. Use it only for steps the agent cannot take itself. It follows [`script.md`](../script.md); this doc adds what is particular to the kind.

| Axis             | Contract                                                                 |
| ---------------- | ------------------------------------------------------------------------ |
| Writes           | Any, through its helpers: the profile's `.env`, GitHub secrets and variables |
| Interactive      | Yes: it runs in the user's terminal, never answered by the agent            |
| Resumable        | By re-running: every value already saved is offered again                |
| Environment gate | The human drives every step                                              |
| Exit `OK`        | Every stage is done                                                      |

**Starts from** [`templates/wizard.py`](templates/wizard.py), with `interactive=True`. The UI is a Python port of the wizard of `mattpocock-skills` and keeps its UX: `wizard = context.wizard(stages)`, then `banner`, `stage` (shown as `Stage n/N`, the screen cleared on a terminal), `say`, `step`, `note`, `warn`, `open_url` (WSL, Windows, macOS, Linux), `pause`, `confirm`, `ask` and `ask_secret` (each offering the saved value), `write_env` (an idempotent upsert into the profile's `.env`, created readable by its owner only), `set_secret` and `set_var` (through `gh`, recorded as still to do when `gh` is not ready) and `finish`, whose summary lists what is still manual. `NO_COLOR` turns colour off.

**Process**, as the mattpocock wizard's:

1. **Scope the procedure**: the end state, every manual step, and which values come back.
2. **Map each stage's journey**: where the human goes (a URL), what they do there, what they copy, and where the value is stored. One stage per place the human goes.
3. **Author** the stages in order, one `stage` each, `STAGES` set to match.
4. **Verify statically**: trace each stage's prompts, the keys written and what `finish` reports, and run `--help`. Never run it end to end.

**Running it**: the user starts it in their own terminal (`uv run <command>.py --profile <profile>`); hand them the exact command.
