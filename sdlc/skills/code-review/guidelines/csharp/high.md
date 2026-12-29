# C#: high

## AsyncLambdaAsAction: An async lambda is never passed where an `Action` is taken

`List<T>.ForEach`, `Parallel.ForEach` and any other method taking an `Action` turn an async lambda into `async void`: nothing awaits it, so the caller carries on before the work ends, and an exception in it can end the process.

**Fix**: await inside a `foreach`, or use `Task.WhenAll` or `Parallel.ForEachAsync` where the work may run at the same time.

## UncaughtAsyncVoid: An `async void` method catches its own exceptions

Nothing can await an `async void` method, so an exception that leaves it goes to the synchronization context or the thread pool, where it usually ends the process. A caller's `try` does not catch it.

**Fix**: return `Task`. In an event handler, which must return `void`, wrap the whole body in `try`/`catch` and log.

## ConcurrentDbContext: One `DbContext` never runs two operations at once

`Task.WhenAll` over queries on the same Entity Framework context throws, or corrupts its tracked state, because a context is not safe for concurrent use. The context may be hidden inside a repository or service that all the tasks share.

**Fix**: await the queries in turn or combine them into one, or give each task its own context from `IDbContextFactory<T>` or a new scope.

## DisposedBeforeAwait: A task that needs a `using` resource is awaited inside its scope

`return client.GetAsync(...)` in a method with `using var client` disposes the client as soon as the task is returned, while the request still runs. Dropping `async` and `await` as an optimization causes it, and so does returning an unread stream or a lazy query.

**Fix**: `return await` inside the scope, and read the result fully before leaving it.
