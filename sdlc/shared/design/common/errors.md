# Errors

Decisions on how an interface reports failure, common to every design kind. The kinds add the mechanism ([`../rest/errors.md`](../rest/errors.md), [`../code/errors.md`](../code/errors.md)). The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### COM-ERR-1: Failures are part of the contract

- **Question:** Does each operation state how it fails?
- **Kind:** default
- **Default:** Yes. Every operation lists the failures a consumer can act on, each with when it happens, as part of its documented contract, beside its inputs and outputs.
- **Alternatives:** Document the success path only.
- **Deviate when:** Never.
- **Source:** Joshua Bloch, *Effective Java*, 3rd ed., Item 74, "Document all exceptions thrown by each method"; [RFC 9110, section 15](https://www.rfc-editor.org/rfc/rfc9110.html#section-15) (status codes as part of an operation's semantics).

### COM-ERR-2: Caller errors and provider errors stay apart

- **Question:** Can a consumer tell a failure it caused from one it did not?
- **Kind:** default
- **Default:** Yes. A failure the caller can fix (invalid input, a missing resource, a forbidden action, a conflict with current state) is reported distinctly from a failure of the provider (a dependency down, a bug), so a consumer knows whether to change the request or retry it.
- **Alternatives:** One generic failure.
- **Deviate when:** Never.
- **Source:** [RFC 9110, sections 15.5 and 15.6](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5) (client error and server error classes); *Framework Design Guidelines*, 3rd ed., chapter 7, "Exceptions" (usage errors versus program errors).

### COM-ERR-3: A stable, machine-readable error identity

- **Question:** How does a consumer branch on a specific failure?
- **Kind:** default
- **Default:** Each failure a consumer can act on has a stable identity (a problem type URI, an exception type, an error code) that never changes meaning, separate from its human-readable message, which may change.
- **Alternatives:** Consumers parse the message.
- **Deviate when:** Never.
- **Source:** [RFC 9457, section 3.1.1](https://www.rfc-editor.org/rfc/rfc9457.html#section-3.1.1) ("type"); Joshua Bloch, *Effective Java*, 3rd ed., Item 75, "Include failure-capture information in detail messages".

### COM-ERR-4: No internals in errors

- **Question:** What may an error expose?
- **Kind:** default
- **Default:** What the consumer needs to act: the failure's identity, a message, the offending input. Never stack traces, SQL, file paths, internal host names or whether a resource the caller may not see exists.
- **Alternatives:** Full diagnostic detail.
- **Deviate when:** The consumer is the same team's internal tooling, and the interface is not reachable by others.
- **Source:** [RFC 9457, section 5](https://www.rfc-editor.org/rfc/rfc9457.html#section-5) (Security Considerations); [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html).
