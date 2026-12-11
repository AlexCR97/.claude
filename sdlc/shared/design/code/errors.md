# Errors

How the `code` kind reports failures; the common error decisions in [`../common/errors.md`](../common/errors.md) apply. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### CODE-ERR-1: Exceptions or results

- **Question:** How does a member report an expected failure?
- **Kind:** default
- **Default:** Exceptions for programming errors and for failures the caller cannot reasonably handle at the call site; a result type, or a `Try` pattern (`bool TryGet(out T value)`), for failures that are a normal outcome the caller must branch on (not found, validation, a rule refused).
- **Alternatives:** Exceptions for everything; result types for everything.
- **Deviate when:** The repository uses one style consistently: keep it, and list a mismatch with this default under Suggested improvements.
- **Source:** *Framework Design Guidelines*, 3rd ed., chapter 7, "Exceptions" (the Tester-Doer and Try patterns); Joshua Bloch, *Effective Java*, 3rd ed., Item 69, "Use exceptions only for exceptional conditions", and Item 70.

### CODE-ERR-2: Standard exception types first

- **Question:** Which exception types does the public API throw?
- **Kind:** default
- **Default:** The platform's standard types where they fit (`ArgumentException` and its subtypes, `InvalidOperationException`, `NotSupportedException`); a custom type only when a caller will catch it specifically, derived from the closest standard type.
- **Alternatives:** A custom type per failure.
- **Deviate when:** Never throw `Exception` or `SystemException` themselves.
- **Source:** Joshua Bloch, *Effective Java*, 3rd ed., Item 72, "Favor the use of standard exceptions"; *Framework Design Guidelines*, 3rd ed., section 7.3, "Using Standard Exception Types".

### CODE-ERR-3: Define errors out of existence

- **Question:** Can a failure be removed by changing the contract?
- **Kind:** default
- **Default:** Yes where it can: a member whose natural result covers the edge case (deleting what is already absent succeeds; a substring past the end is empty) needs no failure at all.
- **Alternatives:** Report every edge case as a failure.
- **Deviate when:** The caller must know the edge case happened.
- **Source:** John Ousterhout, *A Philosophy of Software Design*, 2nd ed., chapter 10, "Define Errors Out Of Existence".
