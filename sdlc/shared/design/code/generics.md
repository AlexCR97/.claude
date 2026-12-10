# Generics

When and how the public API is generic. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### CODE-GEN-1: Generic only for real variation

- **Question:** Is a type or member generic?
- **Kind:** default
- **Default:** Only where the use cases call it with several types and its behaviour does not depend on which; otherwise concrete.
- **Alternatives:** Generic for anticipated reuse.
- **Deviate when:** Never by anticipation.
- **Source:** [Generics in .NET](https://learn.microsoft.com/dotnet/standard/generics/); Joshua Bloch, *Effective Java*, 3rd ed., Item 29, "Favor generic types".

### CODE-GEN-2: Constraints and variance

- **Question:** How are type parameters constrained?
- **Kind:** default
- **Default:** With the fewest constraints the implementation needs, and with variance (`in`, `out`) on interfaces and delegates where a parameter is only consumed or only produced, so callers can pass related types.
- **Alternatives:** Unconstrained parameters checked at run time.
- **Deviate when:** Never.
- **Source:** Joshua Bloch, *Effective Java*, 3rd ed., Item 31, "Use bounded wildcards to increase API flexibility"; [Covariance and contravariance in generics](https://learn.microsoft.com/dotnet/standard/generics/covariance-and-contravariance).
