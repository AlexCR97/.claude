# Store

The layout of the SDLC home and the keys of a ticket's `ticket.json`. Terms are in [`GLOSSARY.md`](../GLOSSARY.md). For a remote ticket the tracker is authoritative: everything here but `ticket.json`'s `type` and `origin` can be rebuilt from it by `fetch`, so an archive carries a remote ticket as its `ticket.json` alone ([archive.md](archive.md)). Once a remote ticket is delivered, `evict` deletes its whole directory, and its `{source}` directory once empty ([ADR 0023](../docs/adr/0023-delivered-remote-tickets-are-evicted.md)).

## Layout

```
{sdlc home}/
    sdlc.json
    {namespace}/
        namespace.json
        {product}/
            product.json
            {source}/{id}/
                ticket.json
                raw/
                plan.md
                journal/
                proofs/
                diagnoses/
                artifacts/
```

| Path                                          | Holds                                                                                                                            | Format                                                                                                       |
| --------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| `sdlc.json`, `namespace.json`, `product.json` | the config of the home, a namespace and a product                                                                                | `/sdlc:setup`                                                                                                |
| `{source}`                                    | one of `github`, `ado`, `local`                                                                                                  |                                                                                                              |
| `{id}`                                        | the source's id; a local ticket's is a slug of its title                                                                         |                                                                                                              |
| `ticket.json`                                 | the ticket's record                                                                                                              | below                                                                                                        |
| `raw/`                                        | a remote ticket: `raw.json` (the mirror) and the attachments downloaded beside it. A local ticket: `ticket.md` (the ticket file) | [providers/github.md](providers/github.md), [providers/ado.md](providers/ado.md), [adoption.md](adoption.md) |
| `plan.md`                                     | the plan; a remote ticket's is the mirror of its `sdlc-plan` comment, written only by `fetch` under a warning not to edit it, and kept when edited by hand ([plan.md](plan.md) "Upstream"), until then its local plan | [plan.md](plan.md)                                                                                           |
| `journal/`                                    | one file per journal entry; a remote ticket's is part of its mirror, written only by `fetch`                                     | [journal.md](journal.md)                                                                                     |
| `proofs/`                                     | one file per proof comment; a remote ticket's is part of its mirror, written only by `fetch`; a local ticket's is written by `proof post`, its images in `proofs/{time}/` | [proofs.md](proofs.md#the-proof-comment)                                                                     |
| `diagnoses/`                                  | one file per diagnosis comment; a remote ticket's is part of its mirror, written only by `fetch`; a local ticket's is written by `diagnosis post` | [diagnoses.md](diagnoses.md#the-diagnosis-comment)                                                           |
| `artifacts/`                                  | a session cache of scouts and their captures; what lasts goes into the journal or the plan                                       | [artifacts.md](artifacts.md)                                                                                 |

## ticket.json

A JSON object. A writer changes its own keys and keeps every other key.

| Key               | Holds                                                                                             | Written by                                     |
| ----------------- | ------------------------------------------------------------------------------------------------- | ---------------------------------------------- |
| `source`          | `github`, `ado` or `local`                                                                        | `fetch`; adoption for a local ticket           |
| `id`              | the source's id, as a string                                                                      | `fetch`; adoption                              |
| `title`           | the ticket's title                                                                                | `fetch` on every refresh; adoption             |
| `state`           | the source's own state (`open`, `Active`); absent on a local ticket                               | `fetch` on every refresh                       |
| `type`            | `user-story`, `task`, `bug`, `spike` or `tech-debt`                                               | the model, once, at intake, adoption or `plan` |
| `url`             | the ticket's URL in its source; `null` on a local ticket                                          | `fetch` on every refresh; adoption             |
| `fingerprint`     | the [revision](../GLOSSARY.md): `{"rev": N}` for Azure DevOps, `{"sha256": "..."}` for GitHub     | `fetch` on every refresh                       |
| `last_fetched_at` | UTC time of the last refresh, ISO 8601 with seconds                                               | `fetch`                                        |
| `coordinates`     | the ticket's own coordinates, by name: `{"organization", "project"}` or `{"owner", "repository"}` | `fetch`                                        |
| `origin`          | the absolute path an adopted file was copied from; absent for text and a branch                   | adoption                                       |
