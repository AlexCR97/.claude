# Thread safety

What the public API promises about concurrent use. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### CODE-THR-1: Thread safety is documented

- **Question:** Does each type say whether it is safe to use from several threads?
- **Kind:** default
- **Default:** Yes, in its documentation: immutable, thread-safe, conditionally thread-safe (which calls need external synchronization), or not thread-safe.
- **Alternatives:** Leave it to the reader.
- **Deviate when:** Never.
- **Source:** Joshua Bloch, *Effective Java*, 3rd ed., Item 82, "Document thread safety".

### CODE-THR-2: Shared services are thread-safe

- **Question:** Must a type registered as a shared instance be thread-safe?
- **Kind:** default
- **Default:** Yes: a type meant to be a singleton or otherwise shared (a client, a cache, a service in a dependency-injection container's singleton lifetime) is thread-safe; a type holding per-request state is not shared, and its documentation says so.
- **Alternatives:** -
- **Deviate when:** Never.
- **Source:** [Dependency injection guidelines, "Thread safety"](https://learn.microsoft.com/dotnet/core/extensions/dependency-injection-guidelines#thread-safety).
