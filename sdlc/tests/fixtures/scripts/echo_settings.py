"""Kind: report.

A test fixture: prints the settings it resolved."""

from _scriptlib import Context, Option, Script

SCRIPT = Script(
    kind="report",
    description=__doc__,
    writes=False,
    options=[
        Option("greeting", "Greeting:", env="FIXTURE_GREETING", default="from-default"),
        Option("token", "Token:", env="FIXTURE_TOKEN", secret=True, required=False),
    ],
)


def main(context: Context) -> str:
    print(f"greeting={context.settings['greeting']}")
    return "printed"


if __name__ == "__main__":
    SCRIPT.run(main)
