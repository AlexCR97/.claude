# Extensibility and visibility

What consumers may see and extend. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### CODE-EXT-1: Least visibility

- **Question:** Which types and members are public?
- **Kind:** default
- **Default:** Only what the use cases call. Everything else is internal or private, so it can change freely.
- **Alternatives:** Public by default.
- **Deviate when:** Never.
- **Source:** Joshua Bloch, *Effective Java*, 3rd ed., Item 15, "Minimize the accessibility of classes and members".

### CODE-EXT-2: Sealed by default

- **Question:** May consumers inherit from the public API's classes?
- **Kind:** default
- **Default:** No: classes are sealed unless inheritance is a designed extension point, documented with what an override must and must not do.
- **Alternatives:** Unsealed classes.
- **Deviate when:** The design's use cases include extending the class.
- **Source:** Joshua Bloch, *Effective Java*, 3rd ed., Item 19, "Design and document for inheritance or else prohibit it"; *Framework Design Guidelines*, 3rd ed., chapter 6, "Designing for Extensibility".

### CODE-EXT-3: Extension through composition

- **Question:** How do consumers customize behaviour?
- **Kind:** default
- **Default:** By supplying an implementation of a small interface or a delegate the module accepts (a strategy, a callback, an options object), not by subclassing.
- **Alternatives:** Virtual members and subclassing.
- **Deviate when:** The customization needs the base class's protected state.
- **Source:** Joshua Bloch, *Effective Java*, 3rd ed., Item 18, "Favor composition over inheritance".
