# Web connection

Instructions for a connection to a surface of kind `web`: a web application reached the way its users reach it, through pages, signed in as a **proof identity**. Everything in [`generic.md`](generic.md) applies; this adds what is particular to a web application. The policy is [`../connections.md`](../connections.md).

## The connection

The descriptor's `public` object holds `BASE_URL`, the application's root (`https://...`, no trailing slash), and `LOGIN_URL`, the page where sign-in starts, when it is not under `BASE_URL`. The secrets file holds the proof identity, never the developer's own account:

| Shape                 | Secret keys                    | Use                                                                                                                                                                                          |
| --------------------- | ------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Username and password | `LOGIN_USER`, `LOGIN_PASSWORD` | A form sign-in with no second factor, which a script can complete.                                                                                                                           |
| Stored session        | `STORAGE_STATE`                | The path of a Playwright storage-state file holding a signed-in session, for a sign-in a script cannot complete (SSO, MFA). It expires: when it does, the user signs in again to refresh it. |

The names avoid `USER` and `USERNAME`, which are already environment variables. The surface's `instructions.md` holds what sign-in needs that the page does not show (the button that starts SSO, a tenant to pick, how long a session lasts) and the selectors that proved stable; the connection's holds what differs in its environment, such as a tenant only that environment has.

## Signing in by script

The default: a Playwright script run through the verb, so the credential reaches only the script and never the model. Use the project's own Playwright when it has one (its version and browsers are already installed); otherwise Python Playwright on demand, with no install into the project:

```
python "${CLAUDE_PLUGIN_ROOT}/shared/sdlc.py" connection run <profile> -- uv run --with playwright python "<scratch>/prove_login.py"
```

The first run on a machine needs the browser itself: `uv run --with playwright playwright install chromium`, which downloads a browser and so is the user's to approve.

```python
import os, sys
from playwright.sync_api import sync_playwright

base = os.environ["BASE_URL"].rstrip("/")
if not base.startswith("https://"):
    sys.exit("BASE_URL is not https, so no credential was sent")

with sync_playwright() as p:
    browser = p.chromium.launch()
    state = os.environ.get("STORAGE_STATE")
    context = (
        browser.new_context(storage_state=state) if state else browser.new_context()
    )
    page = context.new_page()
    if not state:
        page.goto(os.environ.get("LOGIN_URL", f"{base}/login"))
        page.get_by_label("Email").fill(os.environ["LOGIN_USER"])
        page.get_by_label("Password").fill(os.environ["LOGIN_PASSWORD"])
        page.get_by_role("button", name="Sign in").click()
        page.wait_for_url(f"{base}/**")
    page.goto(f"{base}/orders")
    deciding = page.get_by_role("heading", level=1)
    print(deciding.inner_text())
    out = sys.argv[1] if len(sys.argv) > 1 else "proof.png"
    page.screenshot(path=out.replace(".png", "-full.png"), full_page=True)
    # The reviewer's image: the region that settles the claim, its deciding element outlined.
    deciding.evaluate("el => { el.style.outline = '3px solid #e5484d'; el.style.outlineOffset = '4px'; }")
    region = deciding.locator("xpath=..")
    region.scroll_into_view_if_needed()
    region.screenshot(path=out)
    browser.close()
```

- **Never print what the page echoes about the identity** beyond what the claim needs: a profile page can show the username, a settings page a token.
- **Never fill a credential into a page whose host is not `BASE_URL`'s or `LOGIN_URL`'s.** A redirect to an unexpected host stops the script.
- **No tracing or video of the sign-in.** A Playwright trace records what was typed.
- **Screenshots after sign-in only**, of the page that settles the claim.
- **The reviewer's screenshot is cropped and outlined.** Keep the full page for the record, and take the image the proof comment shows ([`../proofs.md`](../proofs.md#the-proof-comment)) of the region around the deciding element, with that element outlined by CSS injected just before capture. A before and after pair only for a claim about a visible change.
- **Only the proof identity's test data shows.** A crop that would show anyone else's data is masked (`page.screenshot(mask=[...])` over it), or the claim's evidence is a text callout instead.

## Signing in interactively

The fallback, for a sign-in no script completes and no stored session covers: the browser pane, where the user signs the proof identity in once and the sign-in persists. The model never types the credential: it asks the user to sign in on the page, then drives the pages by clicking and reading, as the browser tools allow. Name the sign-in page by the host in its URL. An interactive proof cannot run again by itself; say so in its evidence.

## Writes

Reading pages is read-only. A click that submits a form, places an order, sends a message or changes a setting is a write, and asks first as [`../connections.md`](../connections.md#what-may-run-without-asking) says. A script that clicks through a flow is a write if any step is.
