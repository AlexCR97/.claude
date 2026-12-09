# Live API

The method for proving a claim through an HTTP API in a deployed environment: T5 when the API is the system's real entry point and the claim is about what its client receives, T4 when the API only lets you look inside. The kind's rules are [`rest.md`](../../../shared/connections/rest.md), the policy [`connections.md`](../../../shared/connections.md); this adds what is particular to proving.

## Calling it as its client would

1. **Use the connection that holds the client's credential**: the proof identity for this environment, never an admin key that sees more than the client does. A proof made with a stronger credential than the consumer holds proves nothing about the consumer.
2. **Write one script per claim** that makes the calls the client makes, in the client's order, and prints only what settles the claim: the status, the fields the claim names, a count. Run it through `connection run`, as `rest.md` shows.
3. **Read before you write.** A `GET` that shows the claimed state is a read and runs as [`connections.md`](../../../shared/connections.md#what-may-run-without-asking) allows. A claim that needs a write first (create a record, then read it back) puts the write and its cleanup in the proof plan ([`proofs.md`](../../../shared/proofs.md#proof-plans)).
4. **Wait for an asynchronous operation in separate calls.** A call that starts one (a job's execute, a trigger, a workflow start, a sync) returns before it ends. Make the write alone, print its response, and wait in later read-only calls, each short: `connection run` stops a command after 120 seconds (`SDLC_CLI_TIMEOUT` overrides), and a write whose call timed out leaves its outcome unknown. Find the operation's run by the id the write returned, or as the only run newer than a read taken before the write, never by comparing this machine's clock with the system's.

## Evidence

- Each call's method, path (no credential, no secret query value) and status, and the fields that settle the claim.
- For a negative claim ("a tenant cannot read another's orders"), the refused call and its status: a `403` or `404` that the claim predicts is evidence, and a `200` that it forbids is a disproof to re-check.

## The second route

When a call contradicts the claim, check once more through another route before calling it disproved: the same state through the database connection ([`data.md`](data.md)), the system's log for that request, or the same call made a second time to rule out a cache or a replica lag.
