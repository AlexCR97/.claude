# Python: high

## MutableDefault: A default argument is never mutable

A default is evaluated once, when the function is defined, so a list, dict or set used as one is shared by every call and keeps what earlier calls put in it.

**Fix**: default to `None` and create the value inside the function.

## SharedClassAttribute: A mutable value in a class body is not meant per instance

`items = []` in a class body is one list for all instances, so what one appends, every other sees. Only a dataclass refuses it, and only for some types.

**Fix**: assign it in `__init__`, or use `field(default_factory=list)` in a dataclass. Mark one that is shared on purpose with `ClassVar`.

## DiscardedTask: The result of `asyncio.create_task` is kept

The event loop holds only a weak reference to a task, so one that nothing else refers to can be collected before it finishes, and its exception is noticed late or never.

**Fix**: start it in an `asyncio.TaskGroup`, or keep it in a set, remove it in a done callback and check its exception there.
