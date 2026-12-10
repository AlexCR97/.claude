# Deprecation

Decisions on retiring part of an interface, common to every design kind. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### COM-DEP-1: Deprecate before removing

- **Question:** How is a public element retired?
- **Kind:** default
- **Default:** Mark it deprecated, name its replacement, keep it working through a notice period (COM-DEP-2), then remove it in a major version (COM-VER-1).
- **Alternatives:** Remove it at once.
- **Deviate when:** It was never released to a consumer, or every consumer ships with it (COM-VER-1's exception).
- **Source:** [RFC 9745](https://www.rfc-editor.org/rfc/rfc9745.html) (the Deprecation header); [.NET `ObsoleteAttribute`](https://learn.microsoft.com/dotnet/api/system.obsoleteattribute).

### COM-DEP-2: Notice period

- **Question:** How long does a deprecated element keep working before removal?
- **Kind:** default
- **Default:** At least one released version marks it deprecated, naming its replacement, before the version that removes it; the deprecation announces when removal comes (a version, or for HTTP a `Sunset` date).
- **Alternatives:** A fixed time such as 6 or 12 months; until usage telemetry shows no consumer; a time agreed per consumer.
- **Deviate when:** A contract or the consumers set a longer period (external consumers, a published support policy): use theirs.
- **Source:** [Semantic Versioning 2.0.0](https://semver.org/#how-should-i-handle-deprecating-functionality), "How should I handle deprecating functionality?"; [RFC 8594](https://www.rfc-editor.org/rfc/rfc8594.html) (the Sunset header, which announces the removal date).

### COM-DEP-3: Deprecation is visible in the interface

- **Question:** Where does a consumer learn of a deprecation?
- **Kind:** default
- **Default:** In the interface itself, where tools see it: a `Deprecation` and `Sunset` header and `deprecated: true` in OpenAPI for `rest`; the language's deprecation marker (`[Obsolete]`, `@Deprecated`) with the replacement in its message for `code`. The changelog repeats it.
- **Alternatives:** The changelog alone.
- **Deviate when:** Never.
- **Source:** [RFC 9745](https://www.rfc-editor.org/rfc/rfc9745.html); [OpenAPI 3.1, Operation Object](https://spec.openapis.org/oas/v3.1.0#operation-object) (`deprecated`); Joshua Bloch, *Effective Java*, 3rd ed., Item 56 (documenting with `@deprecated`).
