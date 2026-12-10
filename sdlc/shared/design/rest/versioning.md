# Versioning and deprecation

How the `rest` kind carries versions and announces retirement; the common decisions in [`../common/versioning.md`](../common/versioning.md) and [`../common/deprecation.md`](../common/deprecation.md) apply. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### REST-VER-1: Versioning scheme

- **Question:** Where does the major version appear?
- **Kind:** open
- **Default:** -
- **Alternatives:** In the path (`/v1/orders`); in a query parameter (`?api-version=2026-12-01`); in a header or media type; none, evolving only compatibly (COM-VER-3).
- **Deviate when:** -
- **Source:** [Google AIP-185](https://google.aip.dev/185) (API versioning, major version in the path); [Microsoft REST API Guidelines](https://github.com/microsoft/api-guidelines) (`api-version` query parameter).

### REST-VER-2: Deprecation headers

- **Question:** How does a response announce that its operation is deprecated?
- **Kind:** default
- **Default:** A `Deprecation` header with the date it was deprecated, a `Sunset` header with the removal date once known, and a `Link` with `rel="deprecation"` to the migration notes; the operation is `deprecated: true` in the spec.
- **Alternatives:** The changelog only.
- **Deviate when:** Never.
- **Source:** [RFC 9745](https://www.rfc-editor.org/rfc/rfc9745.html); [RFC 8594](https://www.rfc-editor.org/rfc/rfc8594.html); [OpenAPI 3.1, Operation Object](https://spec.openapis.org/oas/v3.1.0#operation-object).

### REST-VER-3: OpenAPI version

- **Question:** Which OpenAPI version does the spec use?
- **Kind:** default
- **Default:** 3.1, so schemas are JSON Schema 2020-12.
- **Alternatives:** 3.0, when the repository's tooling cannot read 3.1; 3.2, when all of it can.
- **Deviate when:** The repository's existing spec and its generators are 3.0: keep 3.0 for additions, and list the upgrade under Suggested improvements.
- **Source:** [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0).
