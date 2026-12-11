# Design

The method of `/sdlc:design`: designing the public API of a backend, what a REST API or a code module exposes to its consumers, by settling its decisions in an interview, reporting the design, and taking the one next step the developer picks after a yes. A kind doc adds what is particular to one design kind. Terms are in [`GLOSSARY.md`](../GLOSSARY.md); the reasons are in [ADR 0017](../docs/adr/0017-design-is-one-skill-with-kind-docs-and-a-decision-catalog.md).

## Design kinds

A **design kind** is one sort of API the skill designs. Each has a kind doc beside this file, a folder of decision topics, and, where it emits files, a `templates/` folder in that folder.

| Kind   | Kind doc                     | Designs                                                                  | Delivers                                  |
| ------ | ---------------------------- | ------------------------------------------------------------------------ | ----------------------------------------- |
| `rest` | [`design/rest.md`](design/rest.md) | An HTTP API: resources, operations, schemas, status codes, cross-cutting contracts | OpenAPI 3.1, its companion documents, and the DTOs its schemas define |
| `code` | [`design/code.md`](design/code.md) | A code module's public API: interfaces, classes, records, method signatures   | Signatures with contracts, and the contract types they declare |

- **Common decisions** in [`design/common/`](design/common/) apply to every kind. A kind's own topics in `design/{kind}/` add to them, and where both decide the same thing the kind's topic wins.
- **Choosing the kind**: the argument names it. Absent, infer it from the request (endpoints, HTTP, OpenAPI, a frontend's backend: `rest`; an interface, a class, a library, a method: `code`). Where the request fits both or neither, ask which.
- **A new kind** is a new kind doc and its folder, with a row added above. The skill does not change.

## Modes

| Mode          | When                                                                                                                    | Inputs                                                                                                     | Saved on confirmation                                  |
| ------------- | ----------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- | ------------------------------------------------------ |
| **Ticket**    | The argument holds a ticket reference, or the session works on a ticket and the developer says yes to "Design for ticket {ref}?" | The ticket's description, acceptance criteria, attached images and linked documents, read from its mirror | The design record in the ticket's `artifacts/design/`  |
| **On demand** | Anything else                                                                                                           | The documents, images, verbal brief or existing spec given in the conversation                            | Nothing, unless the developer picks "generate docs"    |

- **Never adopt implicitly.** On demand, no ticket is created and nothing is written to the SDLC home.
- **Cite the ticket, never copy it** ([ADR 0004](../docs/adr/0004-ticket-content-is-never-copied-into-a-derived-document.md)). The design record points at a criterion by its number or ID and at an image by its file name. Where the requirements have no IDs, the record assigns `FR-001`, `FR-002` and so on, and a table maps each to where the ticket states it.
- **The design record** is `artifacts/design/{yyyy-mm-dd}-{slug}.md`: the report as confirmed (below), whichever next step is picked. It is append-only, as [`artifacts.md`](artifacts.md) says: a later design on the same ticket writes a new file beside it. `/sdlc:plan` reads every file there.

## Decision catalog

The **decision catalog** is every decision entry in `design/common/` and `design/{kind}/`. Each topic file holds the entries of one area, in this form:

```markdown
### {KIND}-{TOPIC}-{n}: {Short title}

- **Question:** {The decision, as a question the interview can ask}
- **Kind:** {default | open}
- **Default:** {What is applied unless something conflicts; `-` for an open entry}
- **Alternatives:** {The other answers worth weighing}
- **Deviate when:** {The facts that make an alternative the better answer; `-` for an open entry}
- **Source:** {A primary source, linked}
```

- **The ID** is `{KIND}-{TOPIC}-{n}`: `COM` for a common decision, `REST` or `CODE` for a kind's, then a three-letter topic code, then a number. An ID is never reused for another decision. The decisions log, the traceability file and plan steps cite decisions by it.
- **Kind** is `default`, applied without asking unless something below conflicts with it, or `open`, asked every time unless the repository already settles it.
- **Source** cites a primary source: an RFC, a Google AIP, the OpenAPI Specification, or a book or guideline named in the kind doc. Never a secondary summary.
- **An entry may depend on another**: it says so in its Question (`Only when REST-VER-1 is not "none"`), and the interview asks it after that one.

## Discovery

Before the interview, a read-only subagent gathers the facts, so the main conversation keeps only its conclusions. It reads, where they exist:

- the target repository's `docs/design/` and its ADR directory;
- the existing interfaces of the kind (for `rest`: controllers, route tables and OpenAPI files; for `code`: the public types near the one being designed), their naming, and the consumers of what is being designed;
- under a product context, the specs of the product's surfaces (`surface list`, `surface check`), so additions fit the API as it stands;
- in ticket mode, the inputs the Modes table names.

It writes nothing and runs nothing that changes state. A repository with no prior interface of the kind gives no facts, and the catalog's defaults apply.

**Precedence**, highest first:

1. The repository's conventions file, `docs/design/interface-conventions.md`, and its ADRs: decisions the team made. They settle an entry without asking.
2. The existing code and specs, where they decide an entry consistently.
3. The catalog's default.
4. Asking.

## Design tree

The tree the interview walks is every catalog entry of the common topics and the kind's, less what is settled:

- An entry settled by the conventions file or an ADR is out of the tree, and the report lists it as applied.
- A `default` entry the existing code agrees with, or says nothing about, is out of the tree and applied.
- A `default` entry the existing code contradicts is in the tree as a **conflict** (below).
- An `open` entry is in the tree unless the conventions file, an ADR or consistent existing code settles it.
- The kind doc adds what is particular to the design at hand, such as the resources a `rest` design models or the members a `code` design exposes.

## Conflicts with best practice

The skill keeps interfaces moving towards industry best practice instead of copying drift forward.

1. **Each conflict is its own question**: the repository's practice against the catalog's default, with the default's source.
2. **The recommendation** is the default for anything new, unless it would make one consumer-facing interface inconsistent with itself (one API paginating two ways, one module throwing for some failures and returning results for others). Then it recommends consistency now and records a migration suggestion.
3. **Suggested improvements**: every existing interface the facts show falling short of a catalog default goes in the report's section of that name, with the entry's ID, the reason and the source, whether or not the new design touches it.

## The interview

Run the grilling skill [`companions.md`](companions.md) names for the design interview, with the Skill tool, handing it:

- the subject: designing this kind of interface for this purpose, with the inputs read;
- the design tree as the questions, each with the catalog's recommendation (its default, or for an `open` entry the alternative the facts favour) and the entry's ID;
- the facts from discovery as known, and the rule that it asks only what the facts leave open.

Without the companion, ask the whole tree as one numbered list of proposed answers, each with its ID and recommendation, for the developer to confirm or correct, as `companions.md` says.

## Report

The report shows the design itself, never prose about it, in this order:

1. **Design**: what the kind doc says the design is shown as (`rest`: an endpoint table and the OpenAPI fragment; `code`: signatures with a one-line contract per member).
2. **Decisions log**, by ID, in three groups: settled in the interview; applied defaults (from the catalog, the conventions file or an ADR, each with where it came from); deviations from a default, each with its reason.
3. **Suggested improvements**: as above, or "none".
4. **Open questions**: what the inputs and the interview left unknown, never filled by invention.
5. **Traceability**, where the kind doc defines it and there were requirements or mockups.
6. **The confirmation question.**

When the repository has no `docs/design/` folder, the report says, before the confirmation question, that the project-wide decisions (as the conventions file would hold them, below) will be asked again next time.

## Confirmation

The developer confirms the report, corrects it, or stops. A correction reopens only the decisions it disputes: they go back to the interview with every other decision handed over as settled, and the full report is shown again. This repeats until a yes or a stop. Nothing is saved and no next step runs before the yes.

## Contract code

The skill designs; it never implements. The only code it writes is **contract code**: the types a design declares for its consumers, with no behaviour behind them.

- **In:** the project that holds them, created when none exists; interfaces; abstract types whose members are all abstract; DTOs, request and response types, models and records, whose members only hold data; enums; exception types; options types. Documentation comments carry each member's contract.
- **Out:** a member body that does more than assign its inputs (logic, validation, mapping, computed values); a concrete type with behaviour, such as a service, which the design shows as signatures and which gets no file; controllers, handlers, routes and middleware; persistence, migrations and clients; dependency-injection registration; tests.
- **What contract code cannot hold** stays in the report and the design record as signatures, for `/sdlc:implement` or the developer to build.

## Next step

After the yes (and, in ticket mode, saving the design record), ask with `AskUserQuestion`, no option preselected, which one step comes next. The developer picks one.

| Option                             | Shown                                              | Does                                                                                                                                                                                       |
| ---------------------------------- | -------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Stop**                           | Always                                             | Nothing more.                                                                                                                                                                              |
| **Generate docs and/or artifacts** | Always                                             | A second `AskUserQuestion`, multi-select, picks the documents the kind doc lists; then writes them as below. No code.                                                                       |
| **Implement now**                  | Always                                             | Writes the design's contract code, as above and as the kind doc says, under the rules below: the project first when the code belongs in one that does not exist, then the contract types, then a build. Nothing with behaviour: the report names what is left to build, and in ticket mode that `/sdlc:plan <ref>`, then `/sdlc:implement`, builds it. |
| **Add to plan**                    | Ticket mode, when the ticket already has a `plan.md` | `/sdlc:plan <ref>` on its re-run path, asked to add one phase per interface or endpoint group from the design record. Only `plan` writes `plan.md`.                                         |

**Writing files to the repository** (generate docs, and Implement now) changes the workspace:

- **Guard first.** Ask `guard check --op edit --repo <worktree>` ([`guard.md`](guard.md)). On a protected branch, offer a branch: in ticket mode the ticket branch and worktree `guard.md` names, on demand a name the developer confirms. Declined: stop, with the design still in the report (and the record, in ticket mode).
- **Paths.** The kind doc says where each file goes. A spec goes beside the repository's existing spec, as an edit or a new file; documents go in `docs/design/{slug}/` when `docs/design/` exists; contract code goes in the project the API belongs to. Anywhere else, ask for the path. **Never create a folder without a yes.**
- **A new project**, when the contract code belongs in one that does not exist, is created at a path the developer confirms, with the language's own tool (such as `dotnet new classlib`, then `dotnet sln add`), following the layout of the repository's other projects. It adds no package.
- **The conventions file**, `docs/design/interface-conventions.md`, holds the decisions that span the project (casing, versioning scheme, auth scheme, page sizes and the like), by ID, with their values. It is offered **only when `docs/design/` already exists**; without it the report says these decisions will be asked again next time, and no ADR or other file stands in. A conventions file that exists is edited, never replaced: a decision it already holds changes only when the interview settled it differently.
- **Lint** what the kind doc says to lint, with the tools it names, when one is installed; when none is, say so. Never install one.
- **Build** after writing contract code, and report any failure it caused; a fix stays within contract code.
