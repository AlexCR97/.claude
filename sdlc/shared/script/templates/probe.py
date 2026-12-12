# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Kind: probe.

Check that a JSON file holds the profile's items: an example of a probe.
Replace the settings and the checks with the real ones; keep one check per fact,
a group per claim, and the expected values in profile.json.
"""

from __future__ import annotations

import json
from pathlib import Path

from _scriptlib import Context, Exit, Option, Script

SCRIPT = Script(
    kind="probe",
    description=__doc__,
    writes=False,
    options=[
        Option(
            "target_file", "Path of the JSON file to check:", env="EXAMPLE_TARGET_FILE"
        ),
        Option("items", "Items it must hold (profile.json only):", default={}),
    ],
)


def is_object(value: object) -> bool:
    return isinstance(value, dict)


def main(context: Context) -> tuple[Exit, str]:
    probe = context.probe
    target = Path(context.settings["target_file"])
    probe.check("target-exists", target.is_file, group="target")
    document = probe.check(
        "target-parses",
        lambda: json.loads(target.read_text(encoding="utf-8")),
        group="target",
        expected=is_object,
        needs=["target-exists"],
    )
    for item, value in context.settings["items"].items():
        probe.check(
            f"item:{item}",
            lambda item=item: document.value.get(item),
            group="items",
            item=item,
            expected=value,
            needs=["target-parses"],
        )
    return probe.finish()


if __name__ == "__main__":
    SCRIPT.run(main)
