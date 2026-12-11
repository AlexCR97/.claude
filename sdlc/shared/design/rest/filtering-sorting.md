# Filtering and sorting

How the `rest` kind narrows and orders collections. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### REST-FIL-1: Filters come from an allow-list

- **Question:** Which fields can a list be filtered on?
- **Kind:** default
- **Default:** Only the fields a screen's filter controls or a requirement name, each documented per operation as its own query parameter (`?status=OPEN&customerId=...`). A filter the operation does not list is a 400.
- **Alternatives:** Filter on any field; one `filter` expression parameter.
- **Deviate when:** Consumers are other teams building their own queries: one `filter` parameter in the AIP-160 grammar, still limited to a documented set of fields.
- **Source:** [Google AIP-160](https://google.aip.dev/160) (filtering).

### REST-FIL-2: Sorting

- **Question:** How does a client order a list?
- **Kind:** default
- **Default:** One `orderBy` parameter of comma-separated fields from a documented allow-list, each optionally followed by ` desc` (`orderBy=createTime desc,name`). Every list has a documented default order that is stable across pages.
- **Alternatives:** `sort=-createTime`; no sorting.
- **Deviate when:** No screen or requirement sorts the list: no parameter, only the default order.
- **Source:** [Google AIP-132](https://google.aip.dev/132) (ordering).

### REST-FIL-3: Search

- **Question:** How is free-text search exposed?
- **Kind:** default
- **Default:** Where a screen has a search box, one `q` parameter on the list, with what it matches documented.
- **Alternatives:** A separate search endpoint.
- **Deviate when:** Search spans several resources: a `POST /search` custom action (REST-RES-3).
- **Source:** [Microsoft REST API Guidelines](https://github.com/microsoft/api-guidelines) (filtering).
