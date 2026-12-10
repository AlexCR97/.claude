# Authentication and authorization

How the `rest` kind authenticates callers and reports what they may not do. The entry format is in [`../../design.md`](../../design.md#decision-catalog).

### REST-AUT-1: Authentication scheme

- **Question:** How do callers authenticate?
- **Kind:** open
- **Default:** -
- **Alternatives:** OAuth 2.0 bearer access tokens (an identity provider's JWTs); API keys; mutual TLS; a session cookie for a same-site frontend.
- **Deviate when:** -
- **Source:** [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html) (bearer tokens); [OpenAPI 3.1, Security Scheme Object](https://spec.openapis.org/oas/v3.1.0#security-scheme-object).

### REST-AUT-2: Declared per operation

- **Question:** Where does the spec say what each operation requires?
- **Kind:** default
- **Default:** A global `security` requirement in the OpenAPI document, overridden per operation where it differs (a public endpoint, an extra scope), and the scope or role each operation needs in its description.
- **Alternatives:** Document authorization outside the spec.
- **Deviate when:** Never.
- **Source:** [OpenAPI 3.1, Security Requirement Object](https://spec.openapis.org/oas/v3.1.0#security-requirement-object).

### REST-AUT-3: 401 versus 403 versus 404

- **Question:** Which code reports an unauthenticated or unauthorized call?
- **Kind:** default
- **Default:** 401 with a `WWW-Authenticate` header when the caller is not authenticated or its credentials are invalid; 403 when it is authenticated but may not perform the action on a resource it may see; 404 when it may not even know the resource exists.
- **Alternatives:** 403 in every unauthorized case.
- **Deviate when:** Never.
- **Source:** [RFC 9110, sections 15.5.2, 15.5.4 and 15.5.5](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.2) (401, 403, 404; a server may answer 404 to hide a forbidden resource).
