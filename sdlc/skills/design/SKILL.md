---
name: design
description: Designs the public API of a backend, a REST API (OpenAPI 3.1) or a code module's interfaces, classes and method signatures, by settling its decisions in a grilling interview against a catalog of best-practice defaults, then reports the design for confirmation and takes the one next step the developer picks. It writes contract code (interfaces, abstractions, DTOs, models), never behaviour. Works for a ticket or on demand. Use when asked to design an API, endpoints, an OpenAPI spec, or a public interface or class.
argument-hint: "[rest | code] [<ticket reference> | <file | text or idea>]"
---

# Design

Design the interface `$ARGUMENTS` describes. The method is `${CLAUDE_PLUGIN_ROOT}/shared/design.md`: the design kinds, the two modes, the decision catalog, discovery and precedence, conflicts with best practice, the interview, the report, the confirmation and the next step. Each kind adds its own in `${CLAUDE_PLUGIN_ROOT}/shared/design/{kind}.md`. Run scripts as `python "${CLAUDE_PLUGIN_ROOT}/shared/sdlc.py" <verb>` (`python3` where that is the interpreter's name). Terms mean what `${CLAUDE_PLUGIN_ROOT}/GLOSSARY.md` says.

## Inputs

- **The kind**, the first word when it is `rest` or `code`. Absent: infer it from the request, and ask which when the request fits both or neither, as `design.md` says.
- **A ticket reference**: ticket mode. Resolve it with `resolve <reference>`, adding `--context {namespace}[/{product}]` when the session has one; a remote ticket not yet mirrored is fetched with `fetch`.
- **A file, text or an idea**: on-demand mode, with that as the brief. Nothing is adopted.
- **No argument**: when the session has been working on a ticket, ask once "Design for ticket {ref}?": a yes is ticket mode, a no is on demand. Otherwise ask what to design.
- **No `ship` mode.** The interview is the method; a ship run never invokes this skill.

## Steps

1. **Read the inputs.** In ticket mode, run `sync <reference>` (with `--context`), report it as `${CLAUDE_PLUGIN_ROOT}/shared/sync.md` says, then read the ticket from its mirror (`raw/`, or `raw/ticket.md` for a local ticket): its description, acceptance criteria, attached images and linked documents. On demand, read what the conversation gives.
2. **Discover.** Run a read-only subagent over the target repository and, under a product context, the product's surfaces (`surface list`, `surface check`), for the facts `design.md` and the kind doc name: the conventions file and ADRs, the existing interfaces of the kind and their consumers. Keep its conclusions, not its file dumps.
3. **Run the kind's own steps**, from its kind doc (for `rest`, the screen and requirement inventories, the resources, the operations and the schemas; for `code`, the consumers, the use cases and the draft public API).
4. **Build the design tree** from `${CLAUDE_PLUGIN_ROOT}/shared/design/common/` and `${CLAUDE_PLUGIN_ROOT}/shared/design/{kind}/`, less what precedence settles, plus the conflicts and the items step 3 drafted, as `design.md` says.
5. **Interview.** Run the grilling skill [`companions.md`](../../shared/companions.md) names for the design interview, with the Skill tool, handing it the subject, the tree with each entry's recommendation and ID, and the facts as known; for `code`, use the vocabulary of the `codebase-design` companion when it is installed. Without the grilling companion, ask the tree as one numbered list of proposed answers to confirm or correct.
6. **Report** the design in the order `design.md` gives: the design as the kind doc shows it, the decisions log, Suggested improvements, open questions, traceability where the kind defines it, then the confirmation question.
7. **Confirm.** A correction reopens only the disputed decisions: interview them again with the rest handed over as settled, and show the full report again. Repeat until a yes or a stop. A stop ends the run with nothing written.
8. **Save the record**, in ticket mode only: write the report as confirmed to `{ticket directory}/artifacts/design/{yyyy-mm-dd}-{slug}.md`, a new file beside any earlier one, and say where it is.
9. **Next step.** Ask with `AskUserQuestion`, no option preselected, which one comes next: **Stop**, **Generate docs and/or artifacts**, **Implement now**, and, in ticket mode when the ticket has a `plan.md`, **Add to plan**. Carry out the one picked as `design.md`'s Next step section says: the guard before any repository write, the paths, the conventions file only when `docs/design/` exists, no folder without a yes, and the kind's lint or build. **Implement now** writes only contract code, as `design.md`'s Contract code section and the kind doc say, and reports what is left to build.

## Invariants

- Discovery and the interview change nothing. Before the yes to the report, nothing is written anywhere.
- In ticket mode, the design record under `artifacts/design/` is written after the yes, whichever next step is picked; it is append-only. On demand, nothing goes to the SDLC home, and no ticket is created.
- The ticket's content is cited by reference in every file, never copied.
- Every repository write passes `guard check --op edit` first, and on a protected branch waits for the developer to accept a branch; a refusal is final.
- Never invents a field, member or requirement: what the inputs leave unknown is an open question.
- Never creates a folder without a yes, and offers the conventions file only where `docs/design/` already exists.
- Never installs a linter, a generator or a package; a missing tool is reported.
- Never implements behaviour. The only code it writes is contract code: the project that holds it, interfaces, abstract types, DTOs, models, records, enums, exceptions and options, with no member body beyond assigning its inputs. A type with behaviour stays as signatures in the design.
- Never commits, pushes or opens a pull request.
- Only `plan` writes `plan.md`: in ticket mode, "Add to plan" goes through `/sdlc:plan`.
