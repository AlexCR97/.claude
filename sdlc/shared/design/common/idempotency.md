# Idempotency and safety

Decisions on what repeating an operation does, common to every design kind. The REST kind adds the header ([`../rest/idempotency.md`](../rest/idempotency.md)). The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### COM-IDE-1: Reads change nothing

- **Question:** May an operation that reads also change state?
- **Kind:** default
- **Default:** No. A read has no effect a consumer can observe, so calling it any number of times is safe.
- **Alternatives:** Reads with side effects (counters, "mark as read").
- **Deviate when:** The side effect is invisible to consumers (logging, metrics).
- **Source:** [RFC 9110, section 9.2.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1) (safe methods); Bertrand Meyer, *Object-Oriented Software Construction*, 2nd ed., section 23.1 (command-query separation).

### COM-IDE-2: Retry safety is stated

- **Question:** Does each state-changing operation say what a repeat does?
- **Kind:** default
- **Default:** Yes. Each says whether it is idempotent (a repeat has the effect of one call), and when it is not, how a consumer retries safely after a failure whose outcome it does not know.
- **Alternatives:** Leave it to consumers.
- **Deviate when:** Never.
- **Source:** [RFC 9110, section 9.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2) (idempotent methods).

### COM-IDE-3: Retryable creates are made idempotent

- **Question:** How does a consumer retry an operation that creates something without creating it twice?
- **Kind:** default
- **Default:** The consumer supplies a key that identifies the attempt (an idempotency key, or a client-chosen identifier), and the provider returns the first outcome for a repeat of the same key.
- **Alternatives:** Consumers check before retrying; duplicates are tolerated.
- **Deviate when:** A duplicate is harmless and cheap to remove.
- **Source:** [draft-ietf-httpapi-idempotency-key-header](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/) (an Internet-Draft, not yet an RFC); [Google AIP-155](https://google.aip.dev/155) (request identification).
