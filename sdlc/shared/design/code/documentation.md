# Documentation

How the `code` kind documents its contract; the common decisions in [`../common/documentation.md`](../common/documentation.md) apply. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### CODE-DOC-1: Documentation comments on every public element

- **Question:** What do the documentation comments hold?
- **Kind:** default
- **Default:** On every public type and member: `<summary>` (what it does, for the caller), `<param>` with constraints, `<returns>`, `<exception>` for each documented failure, and `<remarks>` for thread safety (CODE-THR-1) and anything non-obvious. The comments describe what the code cannot say, never restate the signature.
- **Alternatives:** Summary only.
- **Deviate when:** Never on a public element.
- **Source:** [Recommended XML tags for C# documentation comments](https://learn.microsoft.com/dotnet/csharp/language-reference/xmldoc/recommended-tags); John Ousterhout, *A Philosophy of Software Design*, 2nd ed., chapter 13, "Comments Should Describe Things that Aren't Obvious from the Code"; Joshua Bloch, *Effective Java*, 3rd ed., Item 56, "Write doc comments for all exposed API elements".
