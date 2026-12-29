# Generic connection

Instructions for a connection of kind `generic`, and the base for every other kind: any system you reach with a command line tool (`mongosh`, `psql`, `temporal`, `kubectl`, `redis-cli`). The policy is [`../connections.md`](../connections.md); read it first.

## Calling

1. **Find the connection.** `connection list` (with `--context` inside a product). Use the connection the user named, or the one whose `keywords`, kind or name fit the system the conversation is about; with several that fit, ask which. Check its `kind`, which comes from the surface it names, and its `production` mark before anything else.
2. **Read what is known about it**, in three layers ([`../surfaces.md`](../surfaces.md#what-goes-in-the-instructions)): the surface's `instructions.md` in the directory `surface list` prints for it, then the connection's in the `directory` `connection list` prints, then its environment's in the one `environment list` prints, each when its `instructions` is true. They hold what earlier sessions found critical to using this system. Its `specs`, from the surface, when it has any, are where to read how the API works; a relative spec path is relative to the surface directory. `connection check` lists the secret key names and the public values; use those names in the command, never a secret.
3. **Compose the command.** The runner starts it without a shell, and the variables exist only in its environment. The way that needs no quoting and puts no credential in the process list is a short script that reads them, written under the session's scratchpad or temp directory and deleted when you are done:

   ```
   python "${CLAUDE_PLUGIN_ROOT}/shared/sdlc.py" connection run <profile> -- python "<scratch>/query.py"
   ```

   The script reads `os.environ["..."]`, prints only what the question needs, and never prints a variable. For a one-liner, wrap the command in a shell instead (`sh -c '...'`, or `pwsh -NoProfile -Command`) and quote it so your own shell does not expand `$VAR` first, where it would be empty.
4. **Preview when unsure** with `--dry-run`: it shows the variable names, the command with any secret masked, and whether the run would be refused, and runs nothing.
5. **Read the envelope.** `exit_code` is the command's own, and a failing command still returns exit 0 from the verb; `stdout` and `stderr` are masked. A `***` in the output is a secret that the command printed.

## Rules for the command

- **Read-only first.** Prefer the tool's read form: a `find`, a `SELECT`, `get`, `list`, `describe`, `--dry-run`. A command you cannot read as read-only is a write and asks first.
- **Never print a variable.** No `echo "$TOKEN"`, no `env`, no `printenv`, no `set`, no debug or verbose flag that echoes a connection string or header; masking is a net, not a plan.
- **Keep a secret out of the arguments.** Once a shell expands `$VAR`, the value is an argument of the tool, visible in this machine's process list while it runs, though never in your context. A script that reads the variable itself avoids this, and so does a tool that reads its credential from the environment (`PGPASSWORD`, or the variables it documents) or from stdin.
- **Keep the secret out of files.** Do not write the command's output to a file unless the user asked for it or a diagnosis rests on it ([the record](../diagnoses.md#the-record)), and never for a production connection.
- **A tool that asks for a password** reads it from its own environment variable or a `--password-stdin`; never type one into a prompt or pass it as an argument you wrote.
- **Bound the work.** Add a limit to a query (`--limit`, `LIMIT`, `head`) so a large collection does not flood the output; the envelope holds all of it.

## When it fails

- **Exit 4:** a refusal. Its `reason` says production, a `sensitive` target, or both. Pass `--approved` only under the target's read approval: the user's message naming it, or their yes to a question naming it, still visible in the conversation. Without one, ask.
- **Exit 1:** the connection is missing, has problems (`connection check` says which), or the command could not be started. Fix the descriptor, its surface, the instructions or the command; never work around it by opening a `.env` file.
- **A non-zero `exit_code`:** the system or the command failed. Read the masked `stderr` and adjust the command, not the credentials.
