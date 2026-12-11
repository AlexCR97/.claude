# Versioning and breaking changes

Decisions on how an interface changes without breaking its consumers, common to every design kind. The kinds add the mechanism ([`../rest/versioning.md`](../rest/versioning.md), [`../code/compatibility.md`](../code/compatibility.md)). The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### COM-VER-1: The compatibility promise

- **Question:** What do consumers rely on between releases?
- **Kind:** default
- **Default:** Semantic versioning of the interface: a breaking change needs a new major version; additions are minor; fixes that change no contract are patches.
- **Alternatives:** Date-based versions; no promise (internal interfaces that ship with all their consumers).
- **Deviate when:** Every consumer is built and released together with the interface, in one repository and one deployment: then no promise is needed, and the report says so.
- **Source:** [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html).

### COM-VER-2: What counts as breaking

- **Question:** Which changes break consumers?
- **Kind:** default
- **Default:** Removing or renaming anything public; changing a type; adding a required input; tightening validation; widening an output's set of values consumers must handle (a new enum member) unless they were told to expect it; changing behaviour the documentation promised. Adding an optional input, a new operation or an output field is not breaking.
- **Alternatives:** -
- **Deviate when:** Never; a kind may list more.
- **Source:** [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html), items 4 to 8; [Microsoft REST API Guidelines](https://github.com/microsoft/api-guidelines/blob/vNext/azure/Guidelines.md) (breaking changes).

### COM-VER-3: Extend compatibly, read tolerantly

- **Question:** How does the interface evolve?
- **Kind:** default
- **Default:** Prefer additive change to a new version. Consumers are told to ignore what they do not know (unknown fields, unknown enum values mapped to a fallback), so additions never break them.
- **Alternatives:** A new version for every change.
- **Deviate when:** A consumer cannot ignore unknowns (a strict schema validator it does not control): then COM-VER-2 counts such additions as breaking for that interface.
- **Source:** [Zalando RESTful API Guidelines](https://opensource.zalando.com/restful-api-guidelines/), "Compatibility" (prefer compatible extensions; prepare clients to accept them).
