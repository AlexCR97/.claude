# REST connection

Instructions for a connection of kind `rest`: an HTTP API reached with a base URL and a credential. Everything in [`generic.md`](generic.md) applies; this adds what is particular to HTTP. The policy is [`../connections.md`](../connections.md).

## The connection

The descriptor's `public` object holds the non-secret values: `BASE_URL`, the API root (`https://...`, no trailing slash), `TOKEN_URL` and `SCOPE` where the scheme needs them. Its surface's `specs` are the API's OpenAPI files or documentation: read them for endpoints and shapes before guessing. The secrets file holds the credentials, and `connection check` lists their names, which say which scheme to use:

| Scheme                      | Secret keys                    | Public keys                      | How it is sent                                               |
| --------------------------- | ------------------------------ | -------------------------------- | ------------------------------------------------------------ |
| Access token (bearer)       | `ACCESS_TOKEN`                 | `BASE_URL`                       | `Authorization: Bearer $ACCESS_TOKEN`                        |
| API key                     | `API_KEY`                      | `BASE_URL`                       | The header or query parameter the API names, from `$API_KEY` |
| Client credentials (OAuth2) | `CLIENT_ID`, `CLIENT_SECRET`   | `BASE_URL`, `TOKEN_URL`, `SCOPE` | Fetch a token first (see below), then send it as a bearer    |
| Basic                       | `BASIC_USER`, `BASIC_PASSWORD` | `BASE_URL`                       | `Authorization: Basic` from the pair, kept off the URL       |

A connection whose keys fit none of these (a refresh token, a client certificate, signed requests) uses a scheme this file does not cover: ask the user how to authenticate and do not guess. The names avoid `USER` and `USERNAME`, which are already environment variables on Unix and Windows; a key of that name would replace the real one inside the command.

## Calling

Write a short script and run it through the verb, as [`generic.md`](generic.md) says. It reads its credentials from `os.environ`, so none reaches a command line, and it refuses redirects, because urllib would otherwise carry the `Authorization` header to wherever a redirect points:

```python
import json, os, sys, urllib.error, urllib.parse, urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


opener = urllib.request.build_opener(NoRedirect)


def call(method, url, headers=None, data=None):
    request = urllib.request.Request(
        url, data=data, headers=headers or {}, method=method
    )
    try:
        with opener.open(request, timeout=30) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode(errors="replace")[:300]


base = os.environ["BASE_URL"].rstrip("/")
if not base.startswith("https://"):
    sys.exit("BASE_URL is not https, so no credential was sent")
status, body = call(
    "GET",
    f"{base}/items?pageIndex=0&pageSize=20",
    {
        "Accept": "application/json",
        "Authorization": f"Bearer {os.environ['ACCESS_TOKEN']}",
    },
)
if status != 200:
    sys.exit(f"GET items: HTTP {status}")
print(
    json.dumps(
        [{k: item.get(k) for k in ("id", "name")} for item in json.loads(body)["data"]]
    )
)
```

```
python "${CLAUDE_PLUGIN_ROOT}/shared/sdlc.py" connection run <profile> -- python "<scratch>/query.py"
```

A `curl` one-liner is the fallback for a quick call: `sh -c 'curl -sS --fail-with-body -H "Authorization: Bearer $ACCESS_TOKEN" "$BASE_URL/items?limit=20"'`. It leaves the token in the process list while it runs.

- **GET and HEAD are the read-only methods.** Anything else is a write and asks first, with the exact request shown: `POST`, `PUT`, `PATCH`, `DELETE`, and a `GET` that the API documents as changing state. The runner cannot tell, so GET-only is yours to hold. The one `POST` that is not a write is the token request below.
- **https only when a credential is sent.** Never send a token over `http://`, and never put it in the URL's query string unless the API allows nothing else, because URLs reach logs.
- **No verbose or trace flags:** not `curl -v`, `--trace`, `--trace-ascii`, `-i` with a header the server echoes, nor `http --verbose`; they print the request headers, which hold the credential.
- **Do not follow redirects blindly.** A redirect to another host can take the `Authorization` header with it. Read the `Location` and decide.
- **A response can echo a secret.** Treat what comes back as data that may hold one; masking covers only the secrets file's values, whole.
- **Page deliberately.** Follow the API's cursor or `pageIndex` and `pageSize`, a bounded number of pages, and say how many you read. When only a count is needed, ask for a page of one and read its `count`.
- **Print only what the question needs.** Filter in the script: ids and names, not whole records, which can hold personal data.

## Client credentials

The token request is a `POST`, and it is not a write: it mints a short-lived token and changes no data, so it needs no yes. Three conditions hold:

- **It goes only to `$TOKEN_URL`**, as a form with `grant_type=client_credentials` and the `SCOPE` when there is one.
- **The token never leaves the script.** Keep it in a variable and use it in the same run; never print it, write it to a file or hand it to a later command. It is not a value of the connection, so masking will not catch it. Fetch a new one for the next run.
- **The connection's own gate still applies.** A production connection is reached only under its read approval, and `--approved` is passed only then.

APIs differ in how they want the client credentials; once a session finds which form an API takes, that is a critical finding for the surface's `instructions.md`, unless its spec already says. The two forms are the form body, `client_id` and `client_secret` beside `grant_type` and `scope` (Authentik, Keycloak and most identity providers accept it), and basic authentication with the pair, which some providers require. Try the one the spec names; a `401` from the token endpoint means the other form, or the wrong credentials, and a `404` means the `TOKEN_URL` path is wrong.

```python
data = urllib.parse.urlencode(
    {
        "grant_type": "client_credentials",
        "client_id": os.environ["CLIENT_ID"],
        "client_secret": os.environ["CLIENT_SECRET"],
        "scope": os.environ.get("SCOPE", ""),
    }
).encode()
status, body = call(
    "POST", os.environ["TOKEN_URL"], {"Accept": "application/json"}, data
)
if status != 200:
    sys.exit(f"token request: HTTP {status}")
token = json.loads(body)["access_token"]
```

## When it fails

A `401` or `403` means the credential lacks the right, not that you should look for another one: report it and ask. A `404` on the token endpoint is a wrong `TOKEN_URL` and on a resource a wrong path: compare with the `specs`. A `429` means slow down. A `5xx` is the system's; retry once at most and report it. A redirect (`301`, `302`, `307`, `308`) is data: report the `Location`.
