# C#: low

## NeedlessPublic: A type used only in its own assembly is `internal`

A public type is a promise to other projects, so nobody dares to change it later. Leave public what a framework finds by reflection or a test project needs.

**Fix**: make it `internal`, and expose the interface or registration method that consumers use.

## AsyncName: A method that returns a task ends in `Async`

Without the suffix, a missing `await` is harder to notice at the call. Controller actions, tests, event handlers and names set by an interface or framework are exempt.

**Fix**: rename it, or follow the file's own convention where it consistently differs.

## ConversionName: `As` gives a view of the same object, `To` a new one

A reader of `AsX()` expects no copy, and that changes show through; of `ToX()`, an independent result that costs an allocation. A swapped prefix leads to edits of shared data, or copies in a hot loop.

**Fix**: rename the method to match what it does.
