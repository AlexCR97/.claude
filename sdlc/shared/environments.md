# Environments

The format of an environment, the place a product's work is deployed and runs live, and how it ties connections and products together. `/sdlc:connect` sets one up, `/sdlc:deploy` deploys to one, `/sdlc:prove-setup` makes one provable, and the `environment` verb of `sdlc.py` lists and checks them ([ADR 0015](../docs/adr/0015-environments-are-first-class.md)). Terms are in [`GLOSSARY.md`](../GLOSSARY.md).

## What an environment is

An **environment** is a directory named after it in the environments home, `~/.sdlc/.environments/`. The home starts with a dot, so it is never a namespace and a whole-home export never includes it, as for connections. `local` is reserved for this machine, as [`local`](#local) says.

```
~/.sdlc/.environments/
└── billing-qa/
    ├── environment.json   the descriptor: required
    ├── instructions.md    how to act there: optional
    └── proofs/            proofs made there without a ticket
```

The directory name follows the profile-name rule: lowercase letters, digits, `.`, `_` and `-`, starting with a letter or digit. Environments are shared: one serves every product that names it.

```json
{
  "production": false,
  "connections": ["billing-qa-api", "billing-qa-db"],
  "keywords": ["billing", "qa"]
}
```

| Key           | Holds                                                                                                                                   |
| ------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| `production`  | Required `true` or `false`. It gates deploys, proofs and every member connection, so it is stated, never guessed from the name.         |
| `connections` | Optional list of the profiles that reach systems in this environment: its **members**. A connection belongs to at most one environment. |
| `keywords`    | Optional list of words and phrases the conversation may use for this environment (`staging`, `billing qa`).                             |

Any other key is a problem, and so is a file that is not a JSON object.

## Products and members

- **A product names its environments** in its `product.json`, as `"environments": ["billing-dev", "billing-qa", "billing-prod"]`, in the order its work is promoted. A namespace or the machine level never lists them.
- **A member is visible wherever its environment is named.** A product's context sees every member of the environments it names as registered, with no `connections` registry entry of its own; the registry stays for connections outside any environment.
- **A member takes its environment's production mark** in every context, over its registry entry, its descriptor and its name ([`connections.md`](connections.md#production)).

## What goes in the instructions

`instructions.md` is markdown for the model about acting in the environment as a real user or consumer would, for any skill that does: `/sdlc:prove` above all, and `/sdlc:query` and `/sdlc:deploy` for what is off limits there. A line belongs there only if, without it, the next session would fail or waste calls finding it out again:

- which surfaces are the real entry points here and how they are reached: the web application's URL, the API and its client, what triggers an asynchronous operation (a job, a workflow run, a sync);
- which surfaces consumers read the result on: a page, a response, a store;
- the proof identities: which credential acts for which member, never a secret;
- the test tenant and test data, how they are marked, and how each kind of write is undone;
- the writes allowed, and the ones off limits: shared configuration, anything that reaches real people or moves money.

It never holds a fact about using one surface, which belongs in that surface's instructions, or in the connection's when it holds only here ([`surfaces.md`](surfaces.md#what-goes-in-the-instructions)), nor a ticket's specifics (an asynchronous operation one ticket created, a folder one test writes to), which belong in the ticket's plan and proof records. Keep it under 200 lines, as for a connection; fewer are better. A line that proved wrong is corrected or removed.

## `local`

`local` is this machine, an environment every SDLC home has: `environment list` always lists it, and it is never production. Its directory is optional and adds what any environment's does: members, the connections to surfaces running here (an app launched by its own command, a container), and `instructions.md`. Its `environment.json` may leave `production` out; `true` is a problem. `/sdlc:prove --env local` proves on this machine through its members when it has them.

## Proofs without a ticket

A proof made with no ticket, such as `/sdlc:prove-setup`'s check or a claim proved on its own, is recorded under the environment's `proofs/{YYYY-MM-DDTHH-MM-SSZ}/`, as [The record](proofs.md#the-record) says. A production environment's results are never saved.

## The verb

Run as `python "${CLAUDE_PLUGIN_ROOT}/shared/sdlc.py" environment <action>`:

- `list`: every environment, `local` always among them, with its `name`, `production`, `connections`, `keywords`, `instructions` (it has an `instructions.md`), `directory`, and the `products` that name it.
- `check`: validates every environment directory and exits 1 when any has a problem: a name that is not a profile name, a missing or invalid `environment.json` (`local`'s may be missing), an unknown key, `production` missing or not a boolean (`local` may leave it out, and is never `true`), `connections` or `keywords` of the wrong shape, a member with no connection directory, or a member that another environment also lists. Its `products` section reports each product that names an environment that does not exist.
