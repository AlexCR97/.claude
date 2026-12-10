# Optionality and nullability

Decisions on absent, null and empty values, common to every design kind. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### COM-OPT-1: Absent, null and empty mean different things

- **Question:** Does the interface tell "not given", "explicitly nothing" and "empty" apart?
- **Kind:** default
- **Default:** Yes, and it says which each input and output allows. Where an update input can be absent (leave unchanged) or null (clear it), both meanings are documented.
- **Alternatives:** Treat them all as one.
- **Deviate when:** The kind has no way to express the difference: then it says which single meaning it uses.
- **Source:** [RFC 7396, section 2](https://www.rfc-editor.org/rfc/rfc7396.html#section-2) (null removes a member, absence leaves it); [JSON Schema 2020-12 Validation, section 6.5.3](https://json-schema.org/draft/2020-12/json-schema-validation#section-6.5.3) (`required`).

### COM-OPT-2: Required unless a default exists

- **Question:** Which inputs are optional?
- **Kind:** default
- **Default:** An input is optional only when a documented default makes sense for most consumers; otherwise it is required. Outputs are always present unless documented as optional, with what absence means.
- **Alternatives:** Everything optional.
- **Deviate when:** Never.
- **Source:** *Framework Design Guidelines*, 3rd ed., chapter 5, "Member Design" (parameter design and defaults).

### COM-OPT-3: Empty collections, never null

- **Question:** What does a collection output hold when there is nothing to return?
- **Kind:** default
- **Default:** An empty collection, never null or absence.
- **Alternatives:** Null.
- **Deviate when:** Never.
- **Source:** Joshua Bloch, *Effective Java*, 3rd ed., Item 54, "Return empty collections or arrays, not nulls"; *Framework Design Guidelines*, 3rd ed., section 8.3, "Collections".
