# Companions

The plugins whose skills sdlc runs at named points, and what it does without them ([ADR 0012](../docs/adr/0012-mattpocock-skills-is-a-recommended-companion.md)). A skill that uses a companion skill names it through this file, never by itself, so an upstream rename changes only the table below. Terms mean what [`GLOSSARY.md`](../GLOSSARY.md) says.

## mattpocock-skills

The one companion. Install it with:

```bash
claude plugin install mattpocock-skills@claude-plugins-official
```

### Skills sdlc runs

| sdlc step                                                                   | Companion skill                     | When                                                                                                                   | Under ship                                                                               | Without it                                                      |
| --------------------------------------------------------------------------- | ----------------------------------- | ---------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------- | --------------------------------------------------------------- |
| `/sdlc:plan` adds a Code Review phase under ship; `/sdlc:implement` runs it | `mattpocock-skills:code-review`     | A ship run's plan has an earlier phase that changes code                                                               | Runs; one round of fixes, the phase's commit                                             | No Code Review phase is planned; one already planned is skipped |
| `/sdlc:implement`, a `bug` ticket's reproduce-and-find-the-cause phase      | `mattpocock-skills:diagnosing-bugs` | Always on that phase                                                                                                   | Runs; the run decides where it would ask, and waits at a step only the user can take     | The phase runs as its steps say                                 |
| `/sdlc:document`, after a change                                            | `mattpocock-skills:domain-modeling` | The change brings a new term or a hard-to-reverse decision, and the repository has a `GLOSSARY.md` or an ADR directory | Skipped; the report lists the terms and decisions                                        | Only the README is updated                                      |
| `/sdlc:prove`, agreeing a ticket's missing acceptance criteria              | `mattpocock-skills:grilling`        | A ticket to prove has no acceptance criteria, or only `TODO`                                                           | Skipped; the run decides the claims, marked not agreed, and writes nothing to the ticket | One numbered list of proposed criteria to confirm or correct    |
| `/sdlc:prove-setup`, its setup interview                                    | `mattpocock-skills:grilling`        | Always; the interview is the skill's method                                                                            | Never runs: `prove-setup` has no ship mode                                               | One numbered list of proposed answers to confirm or correct     |
| `/sdlc:design`, its design interview                                        | `mattpocock-skills:grilling`        | Always; the interview is the skill's method                                                                            | Never runs: `design` has no ship mode                                                    | One numbered list of proposed answers to confirm or correct     |
| `/sdlc:design`, the `code` kind                                             | `mattpocock-skills:codebase-design` | Always for that kind, as the vocabulary of module depth and interfaces in the interview and the report                | Never runs: `design` has no ship mode                                                    | The kind's own docs stand alone                                 |

Each is a skill the model may start. sdlc runs no other companion skill, and none that only the user may type. `/sdlc:deploy` keeps its own offer of `mattpocock-skills:wizard` for a long manual deployment; that offer predates this list and stays as it is.

### Skills the developer runs

The README's cycle names these as steps the developer takes; no sdlc skill runs or suggests them: `/grill-me` or `/grill-with-docs` to settle an idea's decisions, `/to-spec` to write it up, `/to-tickets` to split it into GitHub issues, and `/mattpocock-skills:code-review` outside a ship run, which the model may start but whose timing is the developer's call. The qualified name keeps it apart from Claude Code's own `code-review`. `grilling`, the skill `/grill-me` starts, is in the table above only for the three interviews sdlc runs itself.

## Using a companion skill

- **Installed** means the skill is in the session's list of available skills. Run it with the Skill tool by the name in the table.
- **sdlc keeps its state**: the plan's statuses, the journal and the pull request record stay the sdlc skill's to write. The companion skill supplies the method, and its result is reported the way the sdlc skill reports its own work.
- **Missing**: do what the table's last column says. The first time in a session an sdlc skill needs a companion skill that is not installed, its report says once which one is missing, what it would have done, and the install command above. It never blocks and never asks.
