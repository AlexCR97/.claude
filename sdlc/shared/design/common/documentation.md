# Documentation

Decisions on documenting an interface, common to every design kind. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### COM-DOC-1: Every public element states its contract

- **Question:** What does each operation or member document?
- **Kind:** default
- **Default:** Its purpose in one sentence, each input with its constraints, its output, its failures (COM-ERR-1), its retry safety (COM-IDE-2), and any side effect or ordering a consumer must know.
- **Alternatives:** Purpose only.
- **Deviate when:** Never.
- **Source:** Joshua Bloch, "How to Design a Good API and Why it Matters" (2007): "Document Religiously"; [Recommended XML tags for C# documentation comments](https://learn.microsoft.com/dotnet/csharp/language-reference/xmldoc/recommended-tags).

### COM-DOC-2: The documentation lives with the interface

- **Question:** Where is the contract written?
- **Kind:** default
- **Default:** In the interface's own definition, where tools render it: `summary` and `description` in the OpenAPI document for `rest`; the language's documentation comments for `code`. A separate document only adds guides and examples.
- **Alternatives:** A wiki or separate document.
- **Deviate when:** Never.
- **Source:** [OpenAPI 3.1, Operation Object](https://spec.openapis.org/oas/v3.1.0#operation-object) (`summary`, `description`); [C# documentation comments](https://learn.microsoft.com/dotnet/csharp/language-reference/xmldoc/).

### COM-DOC-3: Examples for every operation

- **Question:** Does each operation carry an example?
- **Kind:** default
- **Default:** Yes: one representative success and one common failure, valid against the interface's own types or schemas.
- **Alternatives:** No examples.
- **Deviate when:** The operation has no inputs and one obvious output.
- **Source:** [OpenAPI 3.1, Example Object](https://spec.openapis.org/oas/v3.1.0#example-object).
