# General: critical

## UntrustedInput: Untrusted input never becomes code, a command, a query or a path unchecked

Input from a request, a file, a message or another system reaches an interpreter only through an interface that keeps data apart from code: a parameterized query, an argument list with no shell, an encoder for the output format. A path built from it is checked, once resolved, to be inside the directory it may reach.

**Fix**: pass the value as a parameter or argument instead of joining it into the text, or check it against an allowlist where no such interface exists.
