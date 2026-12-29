# General: high

## SwallowedError: A failure is handled or passed on, never hidden

An empty handler, or one that logs and returns an empty or default value, tells the caller that the work succeeded. Catching every error where one kind was expected hides bugs in the same way.

**Fix**: catch only the errors this code can do something about, where it can, and let the rest go up. Where failure is acceptable, return it in a form the caller can tell from success.

## UnvalidatedInput: Data from outside is checked where it enters

A declared type does not check a request, a file, a queue message or another system's response at runtime. A missing or odd value then fails far from its source, or is stored. This is about wrong values; hostile ones are `UntrustedInput`.

**Fix**: parse the data once at the boundary into a type that can only hold valid values, and reject what does not fit. Fall back to a default, such as an empty list, only where absence is allowed.

## MissingTimeout: A call to another system has a time limit

Without one, a dependency that hangs holds the caller's threads, connections or locks until it fails too. Many clients wait forever by default, so look up the default when the code sets nothing.

**Fix**: set a limit shorter than the caller's own, and decide what happens when it passes.

## UnsafeRetry: What may run twice has the effect of running once

A timeout does not say whether the work was done, and most queues can deliver a message more than once. Repeating a payment, an email or an insert then doubles it. Retrying at once, or without end, also keeps a struggling system down.

**Fix**: send a key the receiver uses to drop repeats, or record what was already handled. Retry only errors that may pass, a limited number of times, waiting longer each time.

## LeakedResource: A resource is released on every way out, errors included

A connection, file, lock, subscription or temporary file released only on the last line stays held when a line before it fails or returns early. The leak shows only under load or after days.

**Fix**: use the language's scoped construct (`using`, `with`, `defer`, `finally`), and make it clear who releases a resource that is handed on.

## UnawaitedWork: Work that is started is awaited, or has an owner

Nobody sees the error of an async call that is not awaited, and the process or request may end before the work does.

**Fix**: await it, or gather the calls and await them together. Hand work that must outlive the caller to something that tracks it, reports its errors and finishes it at shutdown, such as a queue or a hosted worker.

## BlockingInAsync: Async code never waits by blocking

A synchronous wait, sleep, file read or HTTP call inside async code holds the thread or event loop that other requests need. Waiting on a task synchronously, as `.Result` does, can also deadlock.

**Fix**: use the async version all the way up, or move the blocking call to a worker thread when there is none.

## RaceCondition: Shared state is not checked and changed in separate steps

A field on a long-lived object, a static or module-level variable, or a file is seen by several requests at once, and may change between the check and the use. Look for "if it does not exist, create it" and for request data kept on a shared instance.

**Fix**: do not share the state, or do both steps in one atomic operation: a lock around both, an atomic add, or trying the operation and handling its failure. For values in a database, see `LostUpdate`.

## UnboundedWork: Work that grows with the data has a limit

Loading every row or a whole file into memory, or starting one task per item at once, passes in tests and takes the service down on real data: it runs out of memory or connections, or hits a rate limit.

**Fix**: filter and page in the query, stream, or work in batches with a fixed number running at once. Cap a size that the caller chooses.

## UnsoundCache: A cached value is only served where it is still right

A key that leaves out something the result depends on, such as the user, the language or a filter, serves one caller another's answer. A cache with no expiry or invalidation serves old data, and one with no size limit is a leak.

**Fix**: build the key from every input the result depends on, set an expiry and a size, and clear the entry where the data changes. Do not cache failures by accident.

## BreakingChange: A change keeps working for those who already depend on it

Callers outside the diff, stored data, queued messages and the previous version still running during a deployment all use the old shape. Renaming a field, adding a required one, giving a value a new meaning or dropping a column breaks them, and no test in the diff shows it.

**Fix**: search for every user of what changed. Add the new shape beside the old one, move the users, then remove the old one in a later release.
