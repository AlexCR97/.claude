# Members

How each method and property is shaped. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### CODE-MEM-1: Property or method

- **Question:** Is a member a property or a method?
- **Kind:** default
- **Default:** A property for cheap, side-effect-free state that returns the same value on repeated reads; a method for work, I/O, a new copy each call, or anything that can fail for reasons other than the object's state.
- **Alternatives:** -
- **Deviate when:** Never.
- **Source:** *Framework Design Guidelines*, 3rd ed., section 5.1.3, "Choosing Between Properties and Methods".

### CODE-MEM-2: Parameters

- **Question:** How are a method's inputs shaped?
- **Kind:** default
- **Default:** Few parameters (three or fewer as a rule), the most general type the method needs as input (an interface, `IEnumerable<T>`), the most specific as output; no adjacent parameters of the same type a caller could swap; a parameter object when inputs travel together; no boolean flags that switch behaviour, but two methods or an enum.
- **Alternatives:** Long parameter lists; boolean flags.
- **Deviate when:** Never past the rule without a parameter object.
- **Source:** Joshua Bloch, *Effective Java*, 3rd ed., Item 51, "Design method signatures carefully"; *Framework Design Guidelines*, 3rd ed., section 5.8, "Parameter Design".

### CODE-MEM-3: Overloads and optional parameters

- **Question:** How does a member offer simpler and fuller forms?
- **Kind:** default
- **Default:** Overloads that differ only by adding parameters, each shorter one delegating to the longest, with the same parameter names and order; optional parameters only where the language and the compatibility promise allow (changing a default is a breaking change for compiled callers).
- **Alternatives:** Overloads with unrelated meanings; optional parameters everywhere.
- **Deviate when:** Never overload with the same arity and different meanings.
- **Source:** Joshua Bloch, *Effective Java*, 3rd ed., Item 52, "Use overloading judiciously"; *Framework Design Guidelines*, 3rd ed., section 5.1.1, "Member Overloading".

### CODE-MEM-4: Validate arguments at the boundary

- **Question:** When are inputs checked?
- **Kind:** default
- **Default:** At the start of every public member, failing fast with the language's argument exceptions for invalid inputs, documented in the member's contract.
- **Alternatives:** Trust the caller.
- **Deviate when:** Never on a public member.
- **Source:** Joshua Bloch, *Effective Java*, 3rd ed., Item 49, "Check parameters for validity"; *Framework Design Guidelines*, 3rd ed., section 5.8, "Parameter Design" (argument validation).
