"""Atomic file-write helper used by config + registry persistence.

Pattern: write bytes to a temporary file in the same directory, then
``os.replace`` to the final path. On POSIX this is fully atomic. On
Windows ``os.replace`` is atomic for in-volume renames since Python 3.3.
A crash before the replace leaves the original file intact; a stray
``.tmp`` is unlinked.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path


def write_atomic(path: Path, data: bytes) -> None:
    """Write ``data`` to ``path`` atomically.

    Creates the parent directory if missing. On any error the partial
    temp file is best-effort unlinked and the exception re-raised so
    callers see the underlying IO failure.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
