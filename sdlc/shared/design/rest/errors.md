# Errors

How the `rest` kind reports failures; the common error decisions in [`../common/errors.md`](../common/errors.md) apply. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### REST-ERR-1: Problem Details

- **Question:** What does an error response hold?
- **Kind:** default
- **Default:** `application/problem+json` per RFC 9457: `type` (a URI per problem the API documents), `title`, `status`, `detail`, `instance`. Every non-2xx response uses it.
- **Alternatives:** A custom error envelope.
- **Deviate when:** Never for a new API; an existing envelope is a conflict, as `design.md` says.
- **Source:** [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) (replaces RFC 7807).

### REST-ERR-2: Field validation errors

- **Question:** How does a 400 or 422 say which inputs were wrong?
- **Kind:** default
- **Default:** An `errors` extension member: an array of objects, each with a `pointer` (a JSON Pointer to the field, RFC 6901) and a `detail`, one per failed field, all reported at once.
- **Alternatives:** One error at a time; a map of field to message.
- **Deviate when:** Never.
- **Source:** [RFC 9457, section 3.2](https://www.rfc-editor.org/rfc/rfc9457.html#section-3.2) (extension members); [RFC 6901](https://www.rfc-editor.org/rfc/rfc6901.html).

### REST-ERR-3: 400 versus 422

- **Question:** Which code reports invalid input?
- **Kind:** default
- **Default:** 400 for a request the server cannot parse or that breaks the schema; 422 for a well-formed request that breaks a business rule.
- **Alternatives:** 400 for both.
- **Deviate when:** The repository uses 400 for both consistently: keep it.
- **Source:** [RFC 9110, sections 15.5.1 and 15.5.21](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.1).

### REST-ERR-4: Conflicts with current state

- **Question:** Which code reports a request the resource's state does not allow?
- **Kind:** default
- **Default:** 409 Conflict, with a problem `type` naming the state rule (submitting an order already submitted). A failed `If-Match` precondition is 412, not 409 (REST-CON-1).
- **Alternatives:** 400 or 422.
- **Deviate when:** Never.
- **Source:** [RFC 9110, section 15.5.10](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.10) (409) and [section 15.5.13](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.13) (412).
