# Abstraction kind

Which kind of type each part of the public API is. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### CODE-ABS-1: Interface or class

- **Question:** Is the abstraction an interface, an abstract class or a concrete class?
- **Kind:** default
- **Default:** An interface where consumers need to substitute the implementation (tests, several implementations, dependency injection); a concrete sealed class where there is one implementation and nothing to substitute; an abstract class only to share implementation among subclasses the module itself defines.
- **Alternatives:** An interface for every class.
- **Deviate when:** The repository registers every service through an interface consistently: keep it.
- **Source:** Joshua Bloch, *Effective Java*, 3rd ed., Item 20, "Prefer interfaces to abstract classes"; *Framework Design Guidelines*, 3rd ed., section 4.3, "Choosing Between Class and Interface".

### CODE-ABS-2: Values as records

- **Question:** How are data-carrying types modelled?
- **Kind:** default
- **Default:** As immutable value types with equality by value (`record` in C#), constructed whole and valid; operations return new instances.
- **Alternatives:** Mutable classes with setters.
- **Deviate when:** The type has an identity and a lifecycle (an entity): a class with behaviour that guards its state.
- **Source:** Joshua Bloch, *Effective Java*, 3rd ed., Item 17, "Minimize mutability"; [C# records](https://learn.microsoft.com/dotnet/csharp/language-reference/builtin-types/record).

### CODE-ABS-3: Small, focused interfaces

- **Question:** How many members does an interface hold?
- **Kind:** default
- **Default:** The members one kind of consumer uses together. An interface whose consumers each use a different subset is split by consumer.
- **Alternatives:** One interface per module.
- **Deviate when:** Every consumer uses all of it.
- **Source:** *Framework Design Guidelines*, 3rd ed., chapter 4, "Type Design Guidelines" (interface design); Joshua Bloch, *Effective Java*, 3rd ed., Item 21, "Design interfaces for posterity".
