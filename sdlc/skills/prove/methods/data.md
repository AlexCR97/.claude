# Stored state

The method for proving a claim by reading what a live system stored: its database, its object or file store, its logs. This is T4, inside the system, unless the store is itself where the real consumer reads the result (a report reading a data lake, a downstream asynchronous operation reading a queue), in which case reading it with the consumer's identity is T5. The kind's rules are [`database.md`](../../../shared/connections/database.md) and [`generic.md`](../../../shared/connections/generic.md), the policy [`connections.md`](../../../shared/connections.md).

## Reading it

1. **Name what the claim predicts before you look**: which rows, documents or files should exist, with which values, and which should not. A query written after seeing the data tends to find what it saw.
2. **Query exactly that, bounded**: a count, the few fields the claim names, a `WHERE` on the key the claim is about. Never a whole table or collection, and never personal data beyond what settles the claim.
3. **Pin the time.** When the claim follows an action (a sync ran, a request was made), read what the claim is about before the action and again after it, so an old row cannot pass for a new one. Compare the system's times with the system's own: a snapshot's times, the action's start and end as the system reports them. This machine's clock drifts from the system's by minutes.

## Evidence

- The query, in the form it ran (no credential), and its result: the count or the few values.
- For an absence ("no file for another tenant was written"), the query that would have found it and its empty result.

## The second route

When the stored state contradicts the claim, check once more through another route: the API or the page that shows the same state ([`api.md`](api.md)), the system's log of the action, or the same query on another replica.
