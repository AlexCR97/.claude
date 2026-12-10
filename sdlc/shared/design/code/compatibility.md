# Compatibility and deprecation

How the `code` kind keeps compiled and source consumers working; the common decisions in [`../common/versioning.md`](../common/versioning.md) and [`../common/deprecation.md`](../common/deprecation.md) apply. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### CODE-CMP-1: Binary and source compatibility

- **Question:** Which changes break a code consumer?
- **Kind:** default
- **Default:** Besides COM-VER-2: adding a member to a public interface without a default implementation, adding an abstract member, sealing a class, changing a parameter's default value, reordering or renaming parameters (named arguments), changing a member from field to property, and changing a return type's variance. These need a major version.
- **Alternatives:** -
- **Deviate when:** Every consumer is built with the module (COM-VER-1's exception).
- **Source:** [.NET breaking change rules](https://github.com/dotnet/runtime/blob/main/docs/coding-guidelines/breaking-change-rules.md); Joshua Bloch, *Effective Java*, 3rd ed., Item 21, "Design interfaces for posterity".

### CODE-CMP-2: Deprecation marker

- **Question:** How is a member deprecated?
- **Kind:** default
- **Default:** The language's marker (`[Obsolete("Use X instead.")]`), naming the replacement, kept as a warning through the notice period (COM-DEP-2), an error for one release where the project's process allows, then removed in a major version.
- **Alternatives:** Documentation only.
- **Deviate when:** Never.
- **Source:** [`ObsoleteAttribute`](https://learn.microsoft.com/dotnet/api/system.obsoleteattribute).
