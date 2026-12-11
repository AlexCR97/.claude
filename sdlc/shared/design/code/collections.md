# Collections and immutability

How collections cross the public API. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### CODE-COL-1: Read-only collection outputs

- **Question:** What type does a member or property return for a collection?
- **Kind:** default
- **Default:** A read-only collection type (in C#, `IReadOnlyList<T>`, `IReadOnlyCollection<T>`, `IReadOnlyDictionary<K, V>`), never the mutable concrete type or an array a caller could change.
- **Alternatives:** A mutable list; arrays.
- **Deviate when:** The caller is meant to own and change the result (a fresh copy built for it): a mutable list (in C#, `List<T>`), documented as a copy.
- **Source:** *Framework Design Guidelines*, 3rd ed., section 8.3, "Collections"; Joshua Bloch, *Effective Java*, 3rd ed., Item 50, "Make defensive copies when needed".

### CODE-COL-2: Collection inputs

- **Question:** What type does a parameter take for a collection?
- **Kind:** default
- **Default:** The least capable interface the member needs (`IEnumerable<T>` to iterate once, `IReadOnlyCollection<T>` to count, `IReadOnlyList<T>` to index), and the member copies it when it keeps it.
- **Alternatives:** `List<T>` or arrays.
- **Deviate when:** Never.
- **Source:** *Framework Design Guidelines*, 3rd ed., section 8.3, "Collections"; Joshua Bloch, *Effective Java*, 3rd ed., Item 50.

### CODE-COL-3: Immutable state

- **Question:** May the public API's objects change after construction?
- **Kind:** default
- **Default:** Prefer not: properties without public setters, state set at construction or changed only through methods that guard it.
- **Alternatives:** Public setters.
- **Deviate when:** A framework the type must serve needs setters (a serializer, a binder): then only on that type, never on the domain's.
- **Source:** Joshua Bloch, *Effective Java*, 3rd ed., Item 17, "Minimize mutability"; *Framework Design Guidelines*, 3rd ed., section 5.2, "Property Design".
