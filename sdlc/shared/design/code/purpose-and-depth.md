# Purpose and depth

How much a module's public API hides, and for whom it is designed. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### CODE-PUR-1: Deep modules

- **Question:** How much does the public API expose relative to what it does?
- **Kind:** default
- **Default:** As little as the use cases need: a small public API over substantial behaviour, hiding the decisions likely to change (storage, protocols, algorithms). Each member does a whole job for its caller, not one step the caller must sequence.
- **Alternatives:** A thin public API that mirrors the implementation's steps.
- **Deviate when:** Never by intent; a pass-through layer the design inherits is a Suggested improvement.
- **Source:** John Ousterhout, *A Philosophy of Software Design*, 2nd ed., chapter 4, "Modules Should Be Deep", and chapter 5, "Information Hiding (and Leakage)".

### CODE-PUR-2: Designed from the use cases

- **Question:** What decides which members exist?
- **Kind:** default
- **Default:** The use cases listed before the interview, each written as the consumer's code. A member no use case needs is left out; one can be added later, never removed.
- **Alternatives:** Expose everything the implementation can do.
- **Deviate when:** Never.
- **Source:** Joshua Bloch, "How to Design a Good API and Why it Matters" (2007): "Write to Your API Early and Often" and "When in doubt, leave it out"; *Framework Design Guidelines*, 3rd ed., chapter 2, "Framework Design Fundamentals" (scenario-driven design).

### CODE-PUR-3: Somewhat general-purpose

- **Question:** Is the public API shaped for today's caller or for the concept?
- **Kind:** default
- **Default:** For the concept: members general enough to serve today's use cases and the obvious next ones, without special cases for one caller in their names or parameters.
- **Alternatives:** Shaped exactly to the first caller.
- **Deviate when:** The module is a one-off adapter for a single caller.
- **Source:** John Ousterhout, *A Philosophy of Software Design*, 2nd ed., chapter 6, "General-Purpose Modules are Deeper".
