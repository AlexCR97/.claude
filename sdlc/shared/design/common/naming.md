# Naming

Decisions on the names an interface exposes, common to every design kind. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### COM-NAM-1: Vocabulary

- **Question:** Where do the interface's names come from?
- **Kind:** default
- **Default:** The domain's own terms: the repository's glossary where it has one, else the words the requirements and the domain experts use. One concept has one name across every interface of the product.
- **Alternatives:** The storage model's names (tables, columns); the implementation's names.
- **Deviate when:** Never for a new concept. An existing interface that already names it otherwise is a conflict, as `design.md` says.
- **Source:** Eric Evans, *Domain-Driven Design* (2003), chapter 2, "Communication and the Use of Language" (Ubiquitous Language).

### COM-NAM-2: Name by the consumer's intent

- **Question:** Does a name say what the consumer achieves, or how the provider does it?
- **Kind:** default
- **Default:** What the consumer achieves (`SubmitOrder`, `POST /orders/{id}/submit`), never the mechanism (`InsertOrderRow`, `/order-queue-writer`).
- **Alternatives:** Mechanism names.
- **Deviate when:** The interface is itself infrastructure whose consumers care about the mechanism (a cache, a queue client).
- **Source:** Joshua Bloch, "How to Design a Good API and Why it Matters" (Google Tech Talk, 2007): "Names Matter—API is a Little Language".

### COM-NAM-3: One verb per operation kind

- **Question:** Which verbs name the standard operations?
- **Kind:** default
- **Default:** One fixed set, used everywhere: get (one by identity), list (many), create, update, delete, and a named verb from the domain for anything else. No synonyms (`fetch`, `retrieve`, `remove` beside `get` and `delete`).
- **Alternatives:** A set the repository already uses consistently, which then settles this entry.
- **Deviate when:** The repository's set differs and is consistent: keep it.
- **Source:** [Google AIP-130](https://google.aip.dev/130) (standard methods); *Framework Design Guidelines*, 3rd ed., chapter 3, "Naming Guidelines".

### COM-NAM-4: Abbreviations and acronyms

- **Question:** May names abbreviate?
- **Kind:** default
- **Default:** No abbreviations or contractions; only acronyms more widely known than their expansion (`id`, `url`, `http`), cased as a word by the kind's casing rule (`HttpClient`, `userId`).
- **Alternatives:** Abbreviations the domain uses as words.
- **Deviate when:** The domain's own vocabulary is the abbreviation (COM-NAM-1 wins).
- **Source:** *Framework Design Guidelines*, 3rd ed., section 3.2, "General Naming Conventions".
