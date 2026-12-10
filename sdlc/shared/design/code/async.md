# Asynchrony and cancellation

How the public API exposes work that waits on I/O. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### CODE-ASY-1: Async for I/O

- **Question:** Which members are asynchronous?
- **Kind:** default
- **Default:** Every member that does I/O or waits on another process is asynchronous in the language's own form, named as the language names it (in C#, it returns `Task`, `Task<T>`, or `ValueTask<T>` where measurement shows a hot synchronous path, and ends in `Async`). No synchronous wrapper over async work, and no async wrapper over CPU-bound work.
- **Alternatives:** Synchronous members; both forms of every member.
- **Deviate when:** The consumers are all synchronous and cannot change: then synchronous only, never both.
- **Source:** [Task-based asynchronous pattern (TAP)](https://learn.microsoft.com/dotnet/standard/asynchronous-programming-patterns/task-based-asynchronous-pattern-tap).

### CODE-ASY-2: Cancellation

- **Question:** Can a caller cancel an asynchronous member?
- **Kind:** default
- **Default:** Yes: every asynchronous member that can take noticeable time takes a `CancellationToken` as its last parameter, defaulted where the language allows, and passes it to every call it awaits.
- **Alternatives:** No cancellation.
- **Deviate when:** The work completes in bounded, short time.
- **Source:** [Task-based asynchronous pattern, "Cancellation (optional)"](https://learn.microsoft.com/dotnet/standard/asynchronous-programming-patterns/task-based-asynchronous-pattern-tap#cancellation-optional).

### CODE-ASY-3: Streams of results

- **Question:** How does a member return many items that arrive over time?
- **Kind:** default
- **Default:** An asynchronous stream (`IAsyncEnumerable<T>`) when the items arrive incrementally and the caller can act on each; a task of a collection when the caller needs them all.
- **Alternatives:** Callbacks or events.
- **Deviate when:** The caller always needs the whole set.
- **Source:** [Asynchronous streams](https://learn.microsoft.com/dotnet/csharp/asynchronous-programming/generate-consume-asynchronous-stream).
