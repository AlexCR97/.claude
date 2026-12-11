# Optionality and nullability

How the `code` kind expresses absence; the common decisions in [`../common/optionality.md`](../common/optionality.md) apply. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### CODE-OPT-1: Nullability is declared

- **Question:** Does the public API say which references may be null?
- **Kind:** default
- **Default:** Yes, in the type system: nullable reference types enabled, every parameter and return non-nullable unless absence is meaningful, then annotated nullable (`string?`) and documented.
- **Alternatives:** Leave nullability implicit.
- **Deviate when:** The project has nullable reference types disabled and cannot enable them: document nullability in the contracts, and list enabling them under Suggested improvements.
- **Source:** [Nullable reference types](https://learn.microsoft.com/dotnet/csharp/nullable-references).

### CODE-OPT-2: Absent results

- **Question:** How does a lookup say it found nothing?
- **Kind:** default
- **Default:** A nullable return (`Customer?`) for a single lookup where absence is normal, or the `Try` pattern (CODE-ERR-1); an empty collection for a collection (COM-OPT-3). Never a sentinel value.
- **Alternatives:** An `Option<T>` type; throwing when absent.
- **Deviate when:** The repository already uses an option type consistently: keep it.
- **Source:** Joshua Bloch, *Effective Java*, 3rd ed., Item 55, "Return optionals judiciously".
