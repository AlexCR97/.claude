# Web UI

The method for proving a claim at T5 through a web application's pages, signed in as the environment's proof identity, through a connection to a `web` surface. The kind's rules, sign-in included, are [`web.md`](../../../shared/connections/web.md); the policy is [`connections.md`](../../../shared/connections.md).

## Driving the flow

1. **Write the claim as a user's path**: the pages a user opens, what they enter or click, and what the claim predicts they see. Stop at the first page that settles it.
2. **Script it** with Playwright, signed in as `browser.md` says, one script per claim. Locate by role, label and text, as a user reads the page, never by a CSS path that a restyle breaks. Wait for what the claim is about to appear, not for a fixed time.
3. **Print what settles the claim**: the text, the count of rows, the state of a control. Take a full-page screenshot into the scratchpad for the record. When seeing the page is key to the claim, also take the reviewer's image: cropped to the region that settles it, the deciding element outlined, nothing but the proof identity's test data in view, as [`web.md`](../../../shared/connections/web.md) says. It is what the proof comment shows, and what a reviewer looks at first.
4. **Fall back to driving the browser pane** when no script can sign in or the claim is visual (a layout, a rendering): the user signs the proof identity in, and the check is done by reading and clicking. Say the proof was interactive.

## Evidence

- The path followed, page by page, in a few words.
- The text or values that settle the claim, and the screenshot's name.
- For a negative claim ("a viewer cannot see the Delete button"), the page as the identity sees it and what is absent from it.

## The second route

When a page contradicts the claim, check once more through another route before calling it disproved: the API the page calls ([`api.md`](api.md)), the stored state behind it ([`data.md`](data.md)), or the page reloaded with its cache bypassed. A page that disagrees with its own API is a finding about the page.
