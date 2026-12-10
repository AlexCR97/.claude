# Schemas

How the `rest` kind defines request and response bodies. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### REST-SCH-1: JSON field casing

- **Question:** How are multi-word JSON fields cased?
- **Kind:** open
- **Default:** -
- **Alternatives:** `camelCase` (`orderDate`); `snake_case` (`order_date`).
- **Deviate when:** -
- **Source:** [Google AIP-140](https://google.aip.dev/140) (field names, lowerCamelCase in JSON); [Zalando RESTful API Guidelines](https://opensource.zalando.com/restful-api-guidelines/), "Property names must be snake_case".

### REST-SCH-2: Schema language

- **Question:** How are bodies described?
- **Kind:** default
- **Default:** JSON Schema 2020-12 in OpenAPI 3.1 `components/schemas`, `$ref`'d from operations, with every field's type, `required`, `readOnly` for fields the server sets, and nullability as a type union (`type: [string, "null"]`).
- **Alternatives:** Inline schemas per operation.
- **Deviate when:** Never.
- **Source:** [OpenAPI 3.1, Schema Object](https://spec.openapis.org/oas/v3.1.0#schema-object); [JSON Schema 2020-12](https://json-schema.org/draft/2020-12).

### REST-SCH-3: Every field has an origin

- **Question:** May a schema hold a field no input asks for?
- **Kind:** default
- **Default:** No. Each field traces to a screen element, a requirement or a decision ID, recorded in the design. A field implied but not defined is an open question, never a guess.
- **Alternatives:** Add fields "likely to be needed".
- **Deviate when:** Never.
- **Source:** The [`../rest.md`](../rest.md) step "Define the schemas"; Joshua Bloch, "How to Design a Good API and Why it Matters" (2007): "When in doubt, leave it out".

### REST-SCH-4: Enumerations

- **Question:** Where do enum values come from, and how do they evolve?
- **Kind:** default
- **Default:** From the mockups' dropdowns and the requirements' states, as upper-snake-case strings (`PENDING_APPROVAL`). Consumers are told new values may appear and must map unknown ones to a fallback (COM-VER-3).
- **Alternatives:** Integer codes; lower-case strings.
- **Deviate when:** The repository's existing enums use another case consistently: keep it.
- **Source:** [Google AIP-126](https://google.aip.dev/126) (enumerations); [Zalando RESTful API Guidelines](https://opensource.zalando.com/restful-api-guidelines/), "Use open-ended list of values (x-extensible-enum) for enumeration types".

### REST-SCH-5: Formats of common values

- **Question:** How are dates, times, money and identifiers represented?
- **Kind:** default
- **Default:** Timestamps as RFC 3339 strings in UTC (`format: date-time`); dates as `format: date`; money as an object of a decimal string amount and an ISO 4217 currency code; identifiers as opaque strings, never integers a consumer could do arithmetic on.
- **Alternatives:** Epoch numbers; floating-point money.
- **Deviate when:** Never for money; the repository's identifiers may already be integers, a conflict as `design.md` says.
- **Source:** [RFC 3339](https://www.rfc-editor.org/rfc/rfc3339.html); [ISO 4217](https://www.iso.org/iso-4217-currency-codes.html); [Google AIP-142](https://google.aip.dev/142) (time and duration).

### REST-SCH-6: Response envelope

- **Question:** Are responses wrapped?
- **Kind:** default
- **Default:** No envelope for an item: the resource is the body. A list is an object holding the items under a plural field named for the resource, plus the paging fields (REST-PAG-1), so it can grow without breaking.
- **Alternatives:** A `{ data, meta }` envelope everywhere; a bare array for lists.
- **Deviate when:** Never a bare array.
- **Source:** [Google AIP-132](https://google.aip.dev/132) (list response); [Microsoft REST API Guidelines](https://github.com/microsoft/api-guidelines) (collections).
