# General: critical

## UntrustedInput: Untrusted input never becomes code, a command, a query or a path unchecked

Input from a request, a file, a message or another system reaches an interpreter only through an interface that keeps data apart from code: a parameterized query, an argument list with no shell, an encoder for the output format. A path built from it is checked, once resolved, to be inside the directory it may reach.

**Fix**: pass the value as a parameter or argument instead of joining it into the text, or check it against an allowlist where no such interface exists.

## MissingAuthorization: Every entry point checks that this caller may act on this object

Being signed in is not enough: an ID taken from the request must be checked against what the caller owns or may reach, or changing the ID reaches someone else's data. A new endpoint, message handler or background job needs the check its siblings have. Hiding a button is not a check.

**Fix**: check the permission on the server, against the loaded object, or put the caller's scope in the query itself.

## ExposedSecret: A secret or personal data never reaches code, logs, URLs or error messages

A credential in source stays in the history after it is deleted. Look also at whole requests, configurations or objects that are logged, and at internal errors returned to the caller, which carry such values without naming them.

**Fix**: read secrets from the environment or a secret store, log chosen fields only, and return a general message with an ID to look up. A secret that was already committed is replaced, not only removed.

## PartialWrite: Writes that must succeed together cannot succeed in part

When the second of two writes fails, the first one stays, and the data contradicts itself. The same holds for a write followed by a message or a call to another system, which no database transaction covers, and for a file overwritten in place.

**Fix**: use one transaction. Across systems, store the outgoing message in the same transaction and send it afterwards, or make each step safe to repeat and resume. For a file, write a temporary one and rename it.

## LostUpdate: A stored value is not read, changed and written back unguarded

Two callers that read the same version each write their own, and the later write silently discards the earlier one. A transaction alone does not always prevent this: at the usual default isolation level both still succeed.

**Fix**: change the value in one statement (`SET n = n + 1`), check a version on write and handle the conflict, or lock the row while it is read. For uniqueness, rely on a constraint, not on a query made before the insert.
