# REST design kind

What the `rest` kind adds to [`../design.md`](../design.md): designing an HTTP API, delivered as OpenAPI 3.1, from whatever the requirements, mockups and conversation hold. Its decision topics are in [`rest/`](rest/) and its output templates in [`rest/templates/`](rest/templates/). Everything in `design.md` applies; this adds what is particular to HTTP.

## Scope

- **In:** a new API, or additions to an existing one: resources, operations, schemas, status codes and the cross-cutting contracts; and the DTOs, models and enums its schemas define, as contract code.
- **Out:** reviewing an existing API (beyond the report's Suggested improvements), server code (controllers, handlers, routes, middleware), client or SDK code, GraphQL, gRPC and event APIs, Figma integration (mockups are read as images), publishing to Postman or hosting mocks (a next step may suggest them).

## Inputs

Any mix of these, all optional; with none, the interview is the only source.

| Input                  | Ticket mode                                             | On demand                 |
| ---------------------- | ------------------------------------------------------- | ------------------------- |
| Requirements           | The ticket's description and acceptance criteria        | A document or text given  |
| Mockups                | The ticket's attached images (PNG, JPG)                 | Images given              |
| A verbal brief         | The conversation                                        | The conversation          |
| An existing API        | The repository's spec, and the product's surface specs  | The same, or a spec given |

Requirements are cited by reference, never copied ([ADR 0004](../../docs/adr/0004-ticket-content-is-never-copied-into-a-derived-document.md)). Requirements without IDs get `FR-001`, `FR-002` and so on in the design record only, as `design.md` says.

## Steps this kind adds

Before the interview, after discovery:

1. **Inventory the screens.** For each mockup: its name; its data regions (tables and their columns, cards, counters, badges, the option sources of dropdowns); its user actions (buttons, form submits, inline edits, filters, sort, search, pagination, bulk selection); and where it links. Column headers and form labels are evidence of fields.
2. **Inventory the requirements.** For each requirement: its actors, entities, state transitions, business rules and acceptance criteria.
3. **Model the resources.** Merge the nouns of steps 1 and 2 into resources, as the topics in [`rest/resources.md`](rest/resources.md) decide (nesting, singletons, custom actions). Each resource and each relation is an item of the design tree.
4. **Map actions to operations**, as [`rest/methods.md`](rest/methods.md) decides: each screen action and each requirement becomes at least one operation. A screen load that would need several calls gets an aggregate endpoint only where REST-RES-4 allows it.
5. **Define the schemas**, as [`rest/schemas.md`](rest/schemas.md) decides. Every field has an **origin**: a screen element, a requirement, or the ID of the decision that settled it. **Never invent a field**: a field the inputs imply but do not define is an open question.

The design tree then holds these resources, operations and schemas, the catalog's entries less what is settled, and every gap the inventories found.

## The design in the report

- **An endpoint table**: method, path, purpose, request, responses, status codes; one row per operation.
- **The OpenAPI fragment**: the paths and components the design adds or changes, in YAML.
- **Traceability**, when there were requirements or mockups: screen and requirement against operation, with the **reverse coverage check**: every requirement and screen action maps to at least one operation, and every operation to at least one requirement, screen or decision. A gap is reported, never filled.

## Files it generates

The "generate docs" step offers these, from the templates in [`rest/templates/`](rest/templates/):

| File                 | Holds                                                                                                       | Goes                                                                       |
| -------------------- | ----------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------- |
| `openapi.yaml`       | The spec, OpenAPI 3.1, `$ref`'d schemas and examples, `x-requirements` and `x-screens` on every operation   | Beside the repository's existing spec, as an edit or a new file; else ask  |
| `api-catalog.md`     | The endpoint table                                                                                          | `docs/design/{slug}/` when `docs/design/` exists; else ask                 |
| `traceability.md`    | The screen, operation and requirement matrix, with the reverse coverage check                               | As `api-catalog.md`                                                        |
| `open-questions.md`  | What the inputs and interview left unknown                                                                  | As `api-catalog.md`                                                        |
| The conventions file | The project-wide decisions, by ID                                                                           | `docs/design/interface-conventions.md`, only when `docs/design/` exists    |

`x-requirements` lists the requirement IDs an operation serves and `x-screens` the screens, so the spec carries its own traceability.

## Contract code it writes

"Implement now" writes, from the schemas of the design's OpenAPI fragment, one type per request body, response body, shared model and enum, as [Contract code](../design.md#contract-code) says, in the language and conventions of the API's project:

- members named and typed as the schema says, with its required and nullable marks, and serialization names where the language's casing differs from the API's (REST-SCH-1);
- documentation comments from the schema's descriptions, each type citing its schema (`#/components/schemas/{name}`);
- declarative constraints (attributes or annotations) only where the project already uses them, and no validation logic.

No controller, endpoint, route or handler. The files go in the project the API is served from, at a path the developer confirms, or in a new project created first; then the project is built.

## Lint

After writing the spec, lint it with `redocly lint` or `spectral lint`, whichever is installed (`redocly --version`, `spectral --version`), and report what it found. A finding the design caused is fixed, in the spec and the report. When neither is installed, say so; never install one.

## Sources

The topics cite these, and nothing secondary:

- [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html): HTTP semantics, methods, status codes, conditional requests.
- [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html): Problem Details for HTTP APIs (replaces RFC 7807).
- [RFC 8288](https://www.rfc-editor.org/rfc/rfc8288.html): Web Linking.
- [RFC 7396](https://www.rfc-editor.org/rfc/rfc7396.html) and [RFC 6902](https://www.rfc-editor.org/rfc/rfc6902.html): JSON Merge Patch and JSON Patch.
- [RFC 9745](https://www.rfc-editor.org/rfc/rfc9745.html) and [RFC 8594](https://www.rfc-editor.org/rfc/rfc8594.html): the Deprecation and Sunset headers.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0) and [JSON Schema 2020-12](https://json-schema.org/draft/2020-12).
- [Google AIP](https://google.aip.dev/general): 121, 122, 131 to 136, 154, 155, 158, 160, 193.
- [Microsoft REST API Guidelines](https://github.com/microsoft/api-guidelines) and [Zalando RESTful API Guidelines](https://opensource.zalando.com/restful-api-guidelines/).
