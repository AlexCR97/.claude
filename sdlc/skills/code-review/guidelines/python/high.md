# Python: high

## MutableDefault: A default argument is never mutable

A default is evaluated once, when the function is defined, so a list, dict or set used as one is shared by every call and keeps what earlier calls put in it.

**Fix**: default to `None` and create the value inside the function.
