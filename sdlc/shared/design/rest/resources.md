# Resources and paths

How the `rest` kind models resources and names their paths. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### REST-RES-1: Resource-oriented paths

- **Question:** What do paths name?
- **Kind:** default
- **Default:** Resources, as plural nouns (`/orders`, `/orders/{orderId}`), never verbs or actions; the HTTP method carries the action.
- **Alternatives:** RPC-style paths (`/getOrders`, `/createOrder`).
- **Deviate when:** An operation is not a standard method on a resource: REST-RES-3 applies.
- **Source:** [Google AIP-121](https://google.aip.dev/121) (resource-oriented design); [AIP-122](https://google.aip.dev/122) (resource names).

### REST-RES-2: Nesting depth

- **Question:** How deep may paths nest?
- **Kind:** default
- **Default:** At most two levels (`/orders/{orderId}/lines/{lineId}`), and only where the child cannot exist without its parent. A resource with its own identity is top level, and the relation is a field or a filter.
- **Alternatives:** Deeper nesting that mirrors the data model.
- **Deviate when:** Never past two levels.
- **Source:** [Google AIP-122](https://google.aip.dev/122) (resource names, parents).

### REST-RES-3: Custom actions

- **Question:** How is an operation that is not create, read, update or delete exposed?
- **Kind:** default
- **Default:** `POST /{resource}/{id}/{action}`, the action a verb from the domain (`POST /orders/{orderId}/submit`), returning the resource's new state.
- **Alternatives:** Google's `:action` suffix (`POST /orders/{orderId}:submit`); modelling the state change as a field set by `PATCH`.
- **Deviate when:** The change is a plain field update with no business rule behind it: use `PATCH` (REST-MET-3).
- **Source:** [Google AIP-136](https://google.aip.dev/136) (custom methods).

### REST-RES-4: Aggregate endpoints for a frontend

- **Question:** May an endpoint combine several resources for one screen?
- **Kind:** default
- **Default:** Only where one screen would otherwise need many calls and the result is read-only (a dashboard summary). It shapes the response; business rules and authorization stay in the resource endpoints behind it.
- **Alternatives:** One endpoint per screen; no aggregates.
- **Deviate when:** The frontend team owns a separate backend-for-frontend: the aggregate belongs there, not in this API.
- **Source:** [Microsoft Azure Architecture Center, "Backends for Frontends pattern"](https://learn.microsoft.com/azure/architecture/patterns/backends-for-frontends).

### REST-RES-5: Singletons

- **Question:** How is a resource that exists once per parent or per caller addressed?
- **Kind:** default
- **Default:** As a singleton path with no ID: `/me` for the caller, `/orders/{orderId}/invoice` for one per parent. It supports get and update, not create or delete.
- **Alternatives:** A collection of one.
- **Deviate when:** Never.
- **Source:** [Google AIP-156](https://google.aip.dev/156) (singleton resources).

### REST-RES-6: Path casing

- **Question:** How are multi-word path segments cased?
- **Kind:** open
- **Default:** -
- **Alternatives:** `kebab-case` (`/purchase-orders`); `camelCase` (`/purchaseOrders`); `snake_case`.
- **Deviate when:** -
- **Source:** [Zalando RESTful API Guidelines](https://opensource.zalando.com/restful-api-guidelines/), "Use lowercase separate words with hyphens for path segments"; [Google AIP-122](https://google.aip.dev/122) (collection identifiers in camelCase).
