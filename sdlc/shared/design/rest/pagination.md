# Pagination

How the `rest` kind returns large collections. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### REST-PAG-1: Pagination style

- **Question:** How does a collection response return more items than one page holds?
- **Kind:** default
- **Default:** Cursor pagination: an opaque `pageToken` query parameter in, a `nextPageToken` field out, empty on the last page. Every list operation paginates from its first release, whatever its size today. Field names follow REST-SCH-1's casing.
- **Alternatives:** Offset and limit; page number and size; `Link` headers (RFC 8288) carrying the next and previous URLs instead of a body field.
- **Deviate when:** Consumers need to jump to an arbitrary page (a numbered pager on a screen): offset, with the cost of drift under concurrent writes recorded.
- **Source:** [Google AIP-158](https://google.aip.dev/158); [RFC 8288](https://www.rfc-editor.org/rfc/rfc8288.html).

### REST-PAG-2: Page sizes

- **Question:** What are the default and maximum page sizes?
- **Kind:** open
- **Default:** -
- **Alternatives:** Default 25, maximum 100; default 50, maximum 1000; per collection.
- **Deviate when:** -
- **Source:** [Google AIP-158](https://google.aip.dev/158) (`page_size`, server-chosen default, coerced maximum).

### REST-PAG-3: Page-size requests above the maximum

- **Question:** What happens when a client asks for more than the maximum?
- **Kind:** default
- **Default:** The server returns at most the maximum, without an error; a negative or zero size is a 400.
- **Alternatives:** Reject any size above the maximum with a 400.
- **Deviate when:** Never.
- **Source:** [Google AIP-158](https://google.aip.dev/158).

### REST-PAG-4: Totals

- **Question:** Does a list return a total count?
- **Kind:** default
- **Default:** No, unless a screen shows one; then an optional `totalSize`, which may be an estimate, documented as such.
- **Alternatives:** Always return an exact total.
- **Deviate when:** A requirement needs an exact total and the collection is small enough to count cheaply.
- **Source:** [Google AIP-158](https://google.aip.dev/158) (total size).
