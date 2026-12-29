# Python: medium

## AbandonedGather: A failure in `asyncio.gather` does not leave the other calls running

The first exception reaches the caller at once, while the remaining awaitables go on in the background: they may write after the caller has reported failure, or use a session that is already closed.

**Fix**: use `asyncio.TaskGroup`, which cancels the rest and waits for them. Where every result matters, pass `return_exceptions=True` and check each one.

## SpentIterator: A generator is not read twice, or after its source is closed

A generator, `map`, `filter` or `zip` is empty on the second pass, with no error: a `sum` after a `for` gives 0. One that is returned from inside a `with` block reads a file or session that is already closed.

**Fix**: build a list when the values are needed more than once or after the source closes, or let a generator function hold the `with` itself.

## CachedMethod: `functools.cache` is not put on a method or an `async def`

On a method, the cache keeps every `self` alive, without limit for `cache`. On an `async def` it stores the coroutine, so the second await fails. A cached list or dict is shared by all callers, so one that changes it changes it for all.

**Fix**: use `cached_property` for a value per instance, cache a module-level function of plain arguments, set `maxsize`, and return immutable values.

## TruthyCheck: Absence is tested with `is None`

`if not limit` and `value or default` also take `0`, `""`, `False` and an empty list for a missing value, so a caller who asks for 0 gets the default.

**Fix**: compare with `None`. Truthiness is right where empty and missing mean the same.

## AssertAsCheck: Production code does not validate with `assert`

Python removes `assert` statements when it runs with `-O`, and the check goes with them. An `AssertionError` also tells the caller nothing it can handle.

**Fix**: raise a specific exception. Keep `assert` for tests, and for conditions that only a bug in this code could break.
