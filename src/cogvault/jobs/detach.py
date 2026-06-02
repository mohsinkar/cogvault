import os
import subprocess
from pathlib import Path


def spawn_detached(args: list[str], cwd: Path | None = None) -> int:
    """Spawn a fully detached subprocess; return its pid.

    Detached means: no inherited stdio, no controlling terminal/console,
    survives parent exit. Cross-platform (Windows + POSIX).
    """
    kwargs: dict = {
        "cwd": str(cwd) if cwd else None,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if os.name == "nt":
        DETACHED_PROCESS = 0x00000008
        CREATE_NEW_PROCESS_GROUP = 0x00000200
        kwargs["creationflags"] = DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    p = subprocess.Popen(args, **kwargs)
    return p.pid
