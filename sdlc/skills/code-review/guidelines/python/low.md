# Python: low

## UntypedRecord: Data with fixed fields has a declared type

A dict passed between functions with the same known keys hides its shape: a mistyped key fails at runtime, and no tool can find the uses of a field.

**Fix**: use a `dataclass`, or a `TypedDict` where it must stay a dict. A dict whose keys are data is right as it is.

## PositionalFlags: Arguments that are easy to swap are keyword-only

In `resize(image, 800, 600, True)` nothing shows which number is the width or what `True` turns on, and swapping two of the same type raises no error.

**Fix**: put `*` before the parameters a reader could mix up, flags first of all.

## MissingTypeHints: A public function in typed code declares its parameters and result

An unannotated function turns type checking off for its own body and for what callers do with its result. It applies where the code around it is annotated.

**Fix**: annotate the parameters and the return type, `None` included.

## ImportCycle: An import is not moved into a function to break a cycle

The local import hides that two modules depend on each other, and the cycle comes back with the next import. One kept local to delay a slow or optional dependency is fine.

**Fix**: move what both need into a third module, or pass the dependency in.
