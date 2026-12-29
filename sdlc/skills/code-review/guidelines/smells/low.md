# Smells: low

Signs that a design may be hurting, each a judgement call and never a violation. Every rule says so in its own text, because text above a file's first rule does not reach the reviewer.

## MysteriousName: A name tells the reader what the thing is or does

Judgement call. The reader must open the body, or ask, to learn what a `data`, `process` or `flag2` means, or the name promises something other than what the code does.

**Fix**: rename it after its purpose, with a verb for a function. When no honest name fits, the thing probably does too much: split it.

## DuplicatedCode: The same logic is not written in several places

Judgement call. A fix in one copy must be repeated in the others, and one is missed. Two pieces that look alike but change for different reasons are not duplicates, and two short copies can be better than a wrong abstraction.

**Fix**: extract the shared part into one function, and call it from each place.

## FeatureEnvy: A function works mostly with its own object's data

Judgement call. A method that reads several fields of another object to work something out belongs with that object, and changes whenever its fields do. Code that is separate on purpose, such as a formatter or mapper, is exempt.

**Fix**: move the function, or the part of it that envies, to where the data is.

## DataClumps: Values that always travel together are one type

Judgement call. The same three or four parameters or fields appear side by side in many places, such as a start and an end, and each place checks them again or mixes up their order.

**Fix**: give the group a type, and move the checks that concern it there.

## PrimitiveObsession: A concept with rules is more than a string or a number

Judgement call. An amount without its currency, an ID that any other ID can replace, or a status held as free text lets wrong values through, and its rules are repeated wherever it is used.

**Fix**: wrap it in a small type that is valid from creation. Leave alone a value with no rules that is used in one place.

## RepeatedSwitches: The same choice is not made in several places

Judgement call. The same `switch` or chain of `if`s on one kind or status appears in more than one place, so a new kind means finding them all. One such choice in one place is fine.

**Fix**: make the choice once, through a type per kind or a table from kind to behaviour.

## ShotgunSurgery: One change of behaviour is made in one place

Judgement call. A single small decision, such as a new field or rule, forces matching edits in many files. The diff itself is the evidence: many files with the same small edit.

**Fix**: gather what changes together into one module, even if it was split by technical layer.

## DivergentChange: A module has one reason to change

Judgement call. The same class or file is edited for unrelated reasons, such as its calculation, its storage format and its layout, so work on one risks the others.

**Fix**: split it along those reasons. Size alone is no evidence: name the reasons.

## SpeculativeGenerality: Flexibility is added when something needs it

Judgement call. A parameter nobody passes, an interface or base class with one implementation and no second in sight, or a hook "for later" costs every reader now. An interface that separates code from an outside system, or that tests replace, is in use.

**Fix**: remove it, and write the plain version. Add the option with the first caller that needs it.

## MessageChains: A caller does not walk through one object to reach another

Judgement call. `order.customer.account.region.code` ties the caller to every step of the path, so a change in any of them breaks it. Fluent builders, queries and plain nested data are not chains in this sense.

**Fix**: ask the first object for what is wanted, or pass the caller the object it really needs.

## MiddleMan: A layer does more than pass calls on

Judgement call. A class whose methods mostly forward to another, or a private helper used once whose body is as clear as its name, adds a stop on the way and nothing else. A layer that translates, guards or hides something outside earns its place.

**Fix**: call the target directly, or inline the helper.

## RefusedBequest: A subtype wants all that it inherits

Judgement call. A subclass or implementation that ignores, stubs or throws from inherited members cannot stand in for its parent. When a caller can already reach such a member and get a wrong result, report that as a bug instead.

**Fix**: hold the other object as a field instead of inheriting, or split the parent or interface so that each type takes only what it supports.
