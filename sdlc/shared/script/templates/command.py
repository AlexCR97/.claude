# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Kind: provision.

Upsert the profile's items into a JSON file: an example of a command that writes.
Replace the settings and `main` with the real work; keep the plan before the write.
"""

from __future__ import annotations

import json
from pathlib import Path

from _scriptlib import Context, Option, Script

SCRIPT = Script(
    kind="provision",
    description=__doc__,
    writes=True,
    options=[
        Option(
            "target_file",
            "Path of the JSON file to upsert into:",
            env="EXAMPLE_TARGET_FILE",
        ),
        Option("items", "Items to upsert (profile.json only):", default={}),
    ],
)


def main(context: Context) -> str:
    target = Path(context.settings["target_file"])
    current = json.loads(target.read_text(encoding="utf-8")) if target.is_file() else {}
    desired = {**current, **context.settings["items"]}
    changes = sorted(key for key in desired if current.get(key) != desired[key])
    for key in changes:
        print(f"  upsert {key}: {current.get(key)!r} -> {desired[key]!r}")
    if not changes:
        return "nothing to change"
    if not context.apply:
        return f"plan only: {len(changes)} change(s), nothing was written; re-run with --apply to write"
    target.write_text(json.dumps(desired, indent=2) + "\n", encoding="utf-8")
    return f"wrote {len(changes)} change(s) to {target}"


if __name__ == "__main__":
    SCRIPT.run(main)
