# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Kind: wizard.

Walk through getting an example service's API keys and store them in the profile:
an example of a wizard. Replace the stages with the real procedure, one stage per
step the human takes, and set STAGES to match.
"""

from __future__ import annotations

from _scriptlib import Context, Script

SCRIPT = Script(
    kind="wizard",
    description=__doc__,
    writes=False,
    interactive=True,
    options=[],
)

STAGES = 1


def main(context: Context) -> str:
    wizard = context.wizard(STAGES)
    wizard.banner("Example service setup")

    wizard.stage("Example service: API keys")
    wizard.say("We'll grab your test keys and store them in this profile.")
    wizard.open_url("https://example.com/dashboard/api-keys")
    wizard.step("On the API keys page, copy the publishable key.")
    publishable = wizard.ask("EXAMPLE_PUBLISHABLE_KEY", "Paste the publishable key:")
    wizard.step("Reveal the secret key, then copy it.")
    secret = wizard.ask_secret("EXAMPLE_SECRET_KEY", "Paste the secret key:")
    wizard.write_env("EXAMPLE_PUBLISHABLE_KEY", publishable)
    wizard.write_env("EXAMPLE_SECRET_KEY", secret)

    return wizard.finish()


if __name__ == "__main__":
    SCRIPT.run(main)
