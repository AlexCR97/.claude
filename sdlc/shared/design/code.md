# Code design kind

What the `code` kind adds to [`../design.md`](../design.md): designing the public API of a code module (its interfaces, classes, records and method signatures) for the code that consumes it. Its decision topics are in [`code/`](code/). Everything in `design.md` applies; this adds what is particular to code.

## Scope

- **In:** a new module's public API, or additions to an existing one: which types it exposes, their members and signatures, and their contracts.
- **Out:** the implementation behind the public API (no member gets a body with behaviour, as [Contract code](../design.md#contract-code) says), private and internal members, and reviewing an existing module beyond the report's Suggested improvements.
- **Language:** the catalog is language-agnostic. C# is the dialect for its examples and for the signatures and contract code a design shows, unless the target repository's language is another, which then is used instead.
- **Standalone:** the catalog stands on its own. It references no personal coding-convention rule file; a repository's own conventions (an `.editorconfig`, analyzers, a style guide) are facts discovery reads, ranked as `design.md` says.

## Inputs

What the conversation or the ticket says the module must do, and for whom. Discovery adds the modules around it: the public types near the one being designed, how they name and shape things, and the code that will call the new public API. Requirements are cited by reference in ticket mode, as `design.md` says.

## Steps this kind adds

Before the interview, after discovery:

1. **Name the consumers.** Who calls the public API (another module, another team, the public), and from where. A public API with one caller in the same assembly is not public, and the report says so.
2. **List the use cases.** The calls the consumers make, each as a line of the code they would write. These drive every later decision: a member no use case needs is left out ("When in doubt, leave it out").
3. **Draft the public API.** Types and members that serve the use cases, as [`code/`](code/) decides, starting from the depth of the module (CODE-PUR). Each type and member is an item of the design tree.

When the companion `codebase-design` skill is installed ([`../companions.md`](../companions.md)), use its vocabulary for module depth and interfaces in the interview and the report. Without it, these docs stand alone.

## The design in the report

- **Signatures** in the dialect, one block per type: its declaration and every public member's signature.
- **A one-line contract per member**: what it does, its inputs' constraints, what it returns, how it fails (COM-ERR-1) and whether it is safe to call concurrently (CODE-THR-1).
- **The use cases**, each as the consumer's code against the new public API.

## Files it generates

The "generate docs" step offers:

| File                 | Holds                                                                                   | Goes                                                                    |
| -------------------- | --------------------------------------------------------------------------------------- | ----------------------------------------------------------------------- |
| `design.md`          | The report as confirmed: signatures, contracts, use cases, decisions log, improvements | `docs/design/{slug}/` when `docs/design/` exists; else ask               |
| The conventions file | The project-wide decisions, by ID                                                       | `docs/design/interface-conventions.md`, only when `docs/design/` exists |

## Contract code it writes

"Implement now" writes one file per contract type the design declares, as [Contract code](../design.md#contract-code) says: its interfaces, abstract types, records and DTOs, enums, exceptions and options, each with its documentation comments. A concrete type with behaviour gets no file; its signatures stay in the design for `/sdlc:implement` or the developer.

The files go in the project the public API belongs to, at a path the developer confirms, or in a new project created first. They follow the project's own layout and conventions (namespace from folder, one type per file, file-scoped namespaces where the project uses them), and build: after writing, build the project, and report a failure the contract code caused.

## Sources

The topics cite these, and nothing secondary:

- Krzysztof Cwalina, Jeremy Barton and Brad Abrams, *Framework Design Guidelines*, 3rd ed. (2020).
- John Ousterhout, *A Philosophy of Software Design*, 2nd ed. (2021).
- Joshua Bloch, *Effective Java*, 3rd ed. (2018), and "How to Design a Good API and Why it Matters" (Google Tech Talk, 2007).
- Microsoft's .NET documentation where a topic is about a .NET mechanism (the task-based asynchronous pattern, nullable reference types, breaking-change rules).
