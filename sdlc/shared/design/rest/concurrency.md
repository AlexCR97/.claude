# Concurrency

How the `rest` kind stops concurrent edits from overwriting each other. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### REST-CON-1: Optimistic concurrency with ETags

- **Question:** How does an update avoid losing another client's change?
- **Kind:** default
- **Default:** Every item response carries an `ETag`. `PATCH`, `PUT` and `DELETE` accept `If-Match`; a stale tag is 412 Precondition Failed. Where a screen edits a resource two people can edit at once, `If-Match` is required, and its absence is 428 Precondition Required.
- **Alternatives:** Last write wins; a version field in the body.
- **Deviate when:** Only one actor ever edits the resource: `If-Match` optional.
- **Source:** [RFC 9110, section 13.1.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.1) (If-Match) and [section 8.8.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.8.3) (ETag); [RFC 6585, section 3](https://www.rfc-editor.org/rfc/rfc6585.html#section-3) (428); [Google AIP-154](https://google.aip.dev/154).

### REST-CON-2: Conditional reads

- **Question:** Can a client skip downloading an unchanged resource?
- **Kind:** default
- **Default:** Yes: `GET` honours `If-None-Match` and returns 304 when the tag matches.
- **Alternatives:** No conditional reads.
- **Deviate when:** The resource is never cached or polled.
- **Source:** [RFC 9110, section 13.1.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.2) (If-None-Match).
