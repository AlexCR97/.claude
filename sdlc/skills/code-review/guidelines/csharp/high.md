# C#: high

## AsyncLambdaAsAction: An async lambda is never passed where an `Action` is taken

`List<T>.ForEach`, `Parallel.ForEach` and any other method taking an `Action` turn an async lambda into `async void`: nothing awaits it, so the caller carries on before the work ends, and an exception in it can end the process.

**Fix**: await inside a `foreach`, or use `Task.WhenAll` or `Parallel.ForEachAsync` where the work may run at the same time.
