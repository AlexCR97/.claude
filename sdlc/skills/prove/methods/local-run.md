# Local run

The method for T3 and below: proving a claim on this machine, against the real code and, where it can, its real dependencies. The tiers are [`proofs.md`](../../../shared/proofs.md#tiers).

## T3: the app or its integration tests, with real dependencies

1. **Launch the app the way the project does.** A project skill that runs it (a `run-*` skill in the client's project catalog) comes first, then the built-in `run` skill if available, then the project's own command (a package script, `docker compose up`, `dotnet run`, a Make target). Read how before starting it; never install a package or change the environment to get it running.
2. **Exercise the claim through the app's own entry point**: an HTTP request to the local server, the CLI with real arguments, the page in the browser pane at `localhost`, an asynchronous operation (a job, a worker, a scheduled task) started the way the app starts it.
3. **Or run the project's integration and end-to-end tests** that cover the claim, when they use real dependencies (a container for the database, the real file system). Name the tests run and their result. A test that fakes the system boundary the claim is about is T2 for that claim.
4. **Observe the result where its consumer would**: the response body, the rendered page, the rows written, the file produced.
5. **Stop what you started**: the server, the containers.

## T2: unit tests

Run the unit tests that cover the claim's behaviour, by name. A unit test proves the logic, not the wiring: say what it leaves unchecked.

## T1: static checks

The build and type check of the affected projects, and the code read where the behaviour lives. Reading code is never more than T1, however clear it is.

## Evidence

- The command run and its exit code, and the lines of output that settle the claim, never the whole log.
- For a page, the text that settles the claim; a screenshot when the claim is visual.
- A script that performs the check is the strongest evidence: it can run again after a fix, and its output is what was seen.
