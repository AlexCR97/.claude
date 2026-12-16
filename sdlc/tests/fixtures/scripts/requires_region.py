"""Kind: report.

A test fixture: an unattended command with a required setting and no default."""

from _scriptlib import Context, Option, Script

SCRIPT = Script(
    kind="report",
    description=__doc__,
    writes=False,
    options=[
        Option("region", "Region:", env="FIXTURE_REGION"),
        Option("client_id", "Client id:", env="FIXTURE_CLIENT_ID", required=False),
        Option("tenants", "Tenants (profile.json only):", default=[]),
    ],
)


def main(context: Context) -> str:
    print("main ran")
    return "ran"


if __name__ == "__main__":
    SCRIPT.run(main)
