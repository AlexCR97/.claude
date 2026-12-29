"""
Run a command line tool with a time limit, turning a hang into an `SdlcError`.

`gh`, `az` and `git` can stall on a network or credential prompt; without this a
skill would see a raw traceback instead of an error it can report.
"""

import os
import subprocess
from collections.abc import Mapping
from pathlib import Path

from .errors import SdlcError

DEFAULT_TIMEOUT_SECONDS = 120

# Read per call, not at import, so a slow connection can lengthen the limit without a code change.
TIMEOUT_VARIABLE = "SDLC_CLI_TIMEOUT"


def timeout_seconds() -> float:
    try:
        return float(os.environ[TIMEOUT_VARIABLE])
    except (KeyError, ValueError):
        return DEFAULT_TIMEOUT_SECONDS


def find(tool: str) -> str | None:
    """
    A program's full path, found on PATH alone.

    Windows, and `shutil.which` there, look in the working directory first, which
    may be the checkout of a pull request that brings a `git.exe` of its own.
    """
    endings = [""]
    if os.name == "nt":
        endings = os.environ.get("PATHEXT", ".COM;.EXE;.BAT;.CMD").split(";")
    for folder in os.get_exec_path():
        for ending in endings:
            program = Path(folder, f"{tool}{ending}")
            if (
                program.is_absolute()
                and program.is_file()
                and os.access(program, os.X_OK)
            ):
                return str(program)
    return None


def run(
    command: list[str],
    *,
    cwd: Path | None = None,
    text: bool = False,
    env: Mapping[str, str] | None = None,
    input: bytes | None = None,
) -> subprocess.CompletedProcess:
    limit = timeout_seconds()
    try:
        return subprocess.run(
            command,
            cwd=cwd,
            env=env,
            capture_output=True,
            timeout=limit,
            check=False,
            text=text,
            encoding="utf-8" if text else None,
            input=input,
        )
    except subprocess.TimeoutExpired as error:
        tool = Path(command[0]).stem
        raise SdlcError(
            f"`{tool}` did not answer within {limit:g} seconds",
            hint=f"`{tool}` is probably waiting on a sign-in or the network; "
            f"fix that and try again, or raise {TIMEOUT_VARIABLE}.",
        ) from error
