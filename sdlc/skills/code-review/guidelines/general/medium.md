# General: medium

## DroppedCancellation: A caller's cancellation reaches the work it started

An operation that takes no cancellation signal, or does not pass on the one it has, keeps using the database and network after the caller has gone. A handler that catches every error can also report a cancellation as a failure, or carry on after it.

**Fix**: accept the signal, pass it to every call that takes one, check it in long loops, and let a cancellation through. Do not pass it to a step that must finish once begun, such as undoing a partial change.

## SequentialWaits: Independent slow calls do not wait for each other

Awaiting calls one by one adds up their times, though none needs another's result.

**Fix**: start them together and await them all, within a limit (`UnboundedWork`). Leave them in sequence when they share a connection, session or transaction that allows one operation at a time.

## QueryPerItem: A loop does not make a call that one call outside it could replace

One query or request per item is quick with ten items and slow with ten thousand. It often hides in a property that loads on access, a mapper or a helper called from the loop. The same goes for repeating a costly call whose result does not change.

**Fix**: fetch or write the whole set in one call and look items up by key, or move the call above the loop.

## RedundantWrite: Nothing is saved or announced when nothing changed

Saving an unchanged record still costs a write, moves its modified date and may raise an event that others act on.

**Fix**: compare first, and skip the save and the event when the values are equal.

## UnisolatedFailure: One item's failure does not decide the fate of the rest

In a batch, a consumer loop or a list of event handlers, an uncaught error from one item stops those after it, and a bad message that is retried forever blocks its queue. Where all must succeed or none, `PartialWrite` applies instead.

**Fix**: catch per item, record which one failed and why, go on, and report the failures at the end. Set aside a message that keeps failing.

## LostCause: An error that replaces another keeps it as its cause

Throwing a new error with only a message drops the original's type and stack trace, which are what a diagnosis needs.

**Fix**: attach the original (`raise ... from error`, an inner exception, `cause`), and add what was being attempted and on which ID.

## SilencedCheck: A warning is fixed, not silenced

A suppression comment, a cast or a "this is not null" mark says the author knows better than the tool. When that is wrong, the tool can no longer say so.

**Fix**: change the code so that the check passes. Where the tool is wrong, silence that one rule on that one line, and write why.

## InvalidState: An object cannot be put in a state its own rules forbid

An object built empty and filled in later, a public setter on a value that has rules, or an inner list handed out for anyone to change lets each caller skip the check. The rules then live in the callers, and one of them forgets. Plain data carriers with no rules are exempt.

**Fix**: require what is needed at construction, change state through methods that check it, and expose read-only views. Change the parts of a larger whole through the object that guards it.

## WorkInConstructor: A constructor only assigns

Input, output or business work in a constructor cannot be awaited or cancelled, runs whenever anything builds the object, tests included, and fails where nobody expects it.

**Fix**: take ready values as parameters, and move the work into a factory function or an explicit start method. Checking the arguments is fine.

## StoredDerivedValue: A value that follows from others is computed, not kept beside them

A stored total, flag or count must be updated wherever its sources change, and is wrong as soon as one place forgets.

**Fix**: compute it on read. Where that is measurably too slow, update it in the one place that changes its sources, and say so there.

## ConcreteDependency: Business rules do not create or know the systems around them

A rule that opens its own connection, builds an HTTP client, reads the clock or handles another system's data types cannot be tested without them, and changes whenever they do.

**Fix**: pass the dependency in, and translate outside data into the domain's own types at the edge. This asks for no interface on a class that only computes.

## HiddenSideEffect: A function does nothing its name does not say

A `get`, `is` or `validate` that also saves, sends or changes its argument surprises the caller who runs it twice, or only to look.

**Fix**: split the reading from the changing, or name the effect when the two must stay together. Return a new value instead of changing the one passed in.

## NullCollection: A missing collection is an empty one

Returning null for "none" makes every caller check, and the one that does not fails only when there is no data.

**Fix**: return an empty collection. Where "unknown" and "none" really differ, give each its own explicit result.

## TestCannotFail: A test fails when the behaviour it names breaks

A test that asserts only that nothing was thrown, checks the values its own mock was told to return, computes the expected value as the code does, or catches the failure passes whatever the code does.

**Fix**: assert the outcome a caller sees, against a value written by hand. Break the code once and see the test fail.
