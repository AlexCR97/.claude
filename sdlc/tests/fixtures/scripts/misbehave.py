"""Kind: one-off.

A test fixture: leaks its secret, fails, loses its target or asks, as FIXTURE_MODE says."""

import sys
import urllib.error
from email.message import Message

from _scriptlib import Context, Option, Script

SCRIPT = Script(
    kind="one-off",
    description=__doc__,
    writes=True,
    options=[
        Option("token", "Token:", env="FIXTURE_TOKEN", secret=True),
        Option("mode", "Mode:", env="FIXTURE_MODE"),
    ],
)


def main(context: Context) -> str:
    token = context.settings["token"]
    mode = context.settings["mode"]
    if mode == "echo":
        print(f"token is {token}")
        print(f'error body: {{"detail": "bad token {token}"}}', file=sys.stderr)
        return "echoed"
    if mode == "raise":
        raise RuntimeError(f"server rejected token {token}")
    if mode == "http":
        raise urllib.error.HTTPError(
            "https://example.test", 409, "Conflict", Message(), None
        )
    if mode == "unreachable":
        raise ConnectionError("connection refused")
    if mode == "confirm":
        context.confirm("Delete everything?")
        return "confirmed"
    return "nothing"


if __name__ == "__main__":
    SCRIPT.run(main)
