# Surfaces

The format of a surface, what a system exposes for use, and how a surface, a connection and an environment share the instructions for using it. `/sdlc:connect` sets one up, and the `surface` verb of `sdlc.py` lists and checks them ([ADR 0016](../docs/adr/0016-surfaces.md)). Terms are in [`GLOSSARY.md`](../GLOSSARY.md).

## What a surface is

A **surface** is what a system exposes for someone to use: a web application, a REST API, a database, a CLI, a library. It is the same thing in every environment the system runs in. A **connection** is one surface reached in one environment as one identity, and names its surface ([`connections.md`](connections.md)).

A surface is a directory named after it in the surfaces home, `~/.sdlc/.surfaces/`. The home starts with a dot, so it is never a namespace and a whole-home export never includes it, as for connections.

```
~/.sdlc/.surfaces/
└── billing-api/
    ├── surface.json      the descriptor: required
    ├── instructions.md   how to use it in any environment: optional
    └── openapi.json      anything else it needs, such as a downloaded spec
```

The directory name follows the profile-name rule: lowercase letters, digits, `.`, `_` and `-`, starting with a letter or digit. Name a surface after the system and what it exposes, without an environment (`billing-api`, not `billing-qa-api`). Surfaces are shared: products do not list them, and every connection to the same surface names it.

```json
{
  "kind": "rest",
  "specs": ["https://docs.example.com/openapi.json", "auth-openapi.json"],
  "keywords": ["billing", "invoices", "orders api"]
}
```

| Key        | Holds                                                                                                                                                                                                                                  |
| ---------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `kind`     | Required. What the surface is, as [Kinds](#kinds) lists, or a name of your own.                                                                                                                                                        |
| `specs`    | Optional list of places to read how it works: each an `https://` URL, or a path that is absolute, `~`, or relative to the surface directory. A URL is fetched with no credentials, and a spec behind a login is downloaded here first. |
| `keywords` | Optional list of words and phrases the conversation may use for this surface (`billing`, `orders api`). They join the keywords of every connection naming it.                                                                          |

Any other key is a problem, and so is a file that is not a JSON object.

## Kinds

| Kind       | What it is                                                  | Read with                                            |
| ---------- | ----------------------------------------------------------- | ---------------------------------------------------- |
| `rest`     | An HTTP API                                                 | [`connections/rest.md`](connections/rest.md)         |
| `database` | A database reached with its client or a driver              | [`connections/database.md`](connections/database.md) |
| `web`      | A web application's pages, signed in to as a proof identity | [`connections/web.md`](connections/web.md)           |
| `generic`  | Any system reached with a command line tool                 | [`connections/generic.md`](connections/generic.md)   |
| `cli`      | A command line tool the product ships                       | `generic.md`                                         |
| `desktop`  | A desktop application build                                 | `generic.md`                                         |
| `mobile`   | A mobile application, run in an emulator or on a device     | `generic.md`                                         |
| `library`  | A code library, used from a script or a test                | `generic.md`                                         |
| `queue`    | A message queue or event stream                             | `generic.md`                                         |

A kind of your own is read with `generic.md` too, and the developer's notes for any kind in `~/.claude/docs/connections/{kind}.md` when that file exists.

## Roles

A surface plays a role for a claim being proved ([`proofs.md`](proofs.md)): its **entry point** is the surface the change is triggered through, as a real user or operator triggers it, and its **consumer** is the surface where the result is read, as a real consumer reads it. One surface may be both. A role belongs to a claim, never to a surface: the same API is an entry point for one claim and a consumer for another.

## What goes in the instructions

A surface's `instructions.md` holds what is true of using it in **every** environment: an auth quirk, a required header, a paging rule, a trap, which spec answers what. The test is the one in [What goes in the instructions](connections.md#what-goes-in-the-instructions), and so are its 200-line cap and its rule that a wrong line is corrected or removed.

Instructions come in three layers, each holding only what the one before cannot:

1. **The surface's**, true in every environment.
2. **The connection's**, true only in its environment or for its identity: a base URL quirk, a tenant this identity sees, a host-specific limit.
3. **The environment's**, about acting there as a real user or consumer: its entry points and consumers, test data, the writes allowed and those off limits ([`environments.md`](environments.md#what-goes-in-the-instructions)).

Read them in that order before using a connection. A later layer narrows an earlier one and never repeats it; where two disagree, the later one holds for that environment. A line whose layer is unclear stays on the connection.

## The verb

Run as `python "${CLAUDE_PLUGIN_ROOT}/shared/sdlc.py" surface <action>`:

- `list`: every surface with its `name`, `kind`, `specs`, `keywords`, `instructions` (it has an `instructions.md`), `directory`, and the `connections` that name it.
- `check`: validates every surface directory and exits 1 when any has a problem: a name that is not a profile name, a missing or invalid `surface.json`, `kind` missing or empty, an unknown key, `specs` or `keywords` that are not lists of non-empty strings, a spec URL that is not `https://`, or an `instructions.md` over 200 lines. It warns about a local spec that does not exist here, and about a surface no connection names.
