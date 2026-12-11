# Idempotency

How the `rest` kind makes retries safe; the common decisions in [`../common/idempotency.md`](../common/idempotency.md) apply. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### REST-IDE-1: Idempotency-Key on retryable POSTs

- **Question:** How does a client retry a `POST` without doing it twice?
- **Kind:** default
- **Default:** COM-IDE-3 over HTTP: `POST` operations that create or that trigger an effect (a payment, a notification) accept an `Idempotency-Key` header. A repeat with the same key and body returns the first response; the same key with a different body is 422. Keys expire after a documented period.
- **Alternatives:** Client-chosen IDs with `PUT` (REST-MET-2's deviation); no protection.
- **Deviate when:** The `POST` is a custom action that is already idempotent by its state rule (a second submit is a 409).
- **Source:** [draft-ietf-httpapi-idempotency-key-header](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/), an Internet-Draft, not yet an RFC: treat its details as emerging; [Google AIP-155](https://google.aip.dev/155).

### REST-IDE-2: Methods keep their HTTP semantics

- **Question:** Do `GET`, `PUT` and `DELETE` stay safe or idempotent?
- **Kind:** default
- **Default:** Yes: `GET` is safe, and `PUT` and `DELETE` are idempotent, so clients and proxies may retry them.
- **Alternatives:** -
- **Deviate when:** Never.
- **Source:** [RFC 9110, section 9.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2).
