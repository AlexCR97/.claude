# Methods and status codes

How the `rest` kind maps actions to HTTP methods and their success codes. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### REST-MET-1: Reads

- **Question:** How are a screen load and a lookup exposed?
- **Kind:** default
- **Default:** `GET` on the collection (list) or the item (get), returning 200. Never a body on `GET`.
- **Alternatives:** `POST` for reads with large criteria.
- **Deviate when:** The criteria cannot fit a URL (very long filters): a `POST /{resource}/search` custom action (REST-RES-3), documented as safe.
- **Source:** [RFC 9110, section 9.3.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.1) (GET); [Google AIP-131](https://google.aip.dev/131) and [AIP-132](https://google.aip.dev/132).

### REST-MET-2: Create

- **Question:** How is a resource created?
- **Kind:** default
- **Default:** `POST` on the collection, returning 201 with a `Location` header naming the new resource and its representation in the body.
- **Alternatives:** `PUT` to a client-chosen ID.
- **Deviate when:** The client owns the identity (an external key): `PUT /{resource}/{id}`, idempotent, returning 201 on create and 200 on replace.
- **Source:** [RFC 9110, section 9.3.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.3) (POST) and [section 15.3.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.2) (201 Created); [Google AIP-133](https://google.aip.dev/133).

### REST-MET-3: Update

- **Question:** How is a resource edited?
- **Kind:** default
- **Default:** `PATCH` with a JSON Merge Patch body (`application/merge-patch+json`), returning 200 and the updated resource. `PUT` full replacement only where a screen always submits the whole resource.
- **Alternatives:** JSON Patch (`application/json-patch+json`); `PUT` only.
- **Deviate when:** A field must be set to null and also left unchanged by absence in arrays, or array elements change individually: JSON Patch.
- **Source:** [RFC 5789](https://www.rfc-editor.org/rfc/rfc5789.html) (PATCH); [RFC 7396](https://www.rfc-editor.org/rfc/rfc7396.html); [RFC 6902](https://www.rfc-editor.org/rfc/rfc6902.html); [Google AIP-134](https://google.aip.dev/134).

### REST-MET-4: Delete

- **Question:** How is a resource removed?
- **Kind:** default
- **Default:** `DELETE` on the item, returning 204 with no body. A repeat on a deleted resource returns 404.
- **Alternatives:** 200 with the deleted resource; soft delete with a restore action.
- **Deviate when:** The domain keeps deleted items restorable: a soft delete, with `POST /{resource}/{id}/restore` (REST-RES-3).
- **Source:** [RFC 9110, section 9.3.5](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.5) (DELETE); [Google AIP-135](https://google.aip.dev/135) and [AIP-164](https://google.aip.dev/164) (soft delete).

### REST-MET-5: Long-running operations

- **Question:** How does an operation that cannot finish within a request respond?
- **Kind:** default
- **Default:** 202 Accepted with a `Location` header naming an operation resource the client polls (`GET /operations/{operationId}`) for its status and result.
- **Alternatives:** Hold the request open; a webhook callback.
- **Deviate when:** The consumer already receives events from this system: a callback may replace polling.
- **Source:** [RFC 9110, section 15.3.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3) (202 Accepted); [Google AIP-151](https://google.aip.dev/151) (long-running operations).

### REST-MET-6: The status-code matrix

- **Question:** Which status codes does each operation document?
- **Kind:** default
- **Default:** Every code it can return, per operation: its success code from the entries above, and of 400, 401, 403, 404, 409, 412, 422 and 429 the ones that apply, plus 500. The design's endpoint table shows them.
- **Alternatives:** Document success codes only.
- **Deviate when:** Never.
- **Source:** [RFC 9110, section 15](https://www.rfc-editor.org/rfc/rfc9110.html#section-15); [RFC 6585, section 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4) (429).
