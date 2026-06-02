"""Writer for cogvault ~/.claude artifacts.

Renders bundled markdown templates (agents, skills, commands) into the
user's Claude Code home directory. Honors user edits by detecting a
managed-marker header line; refuses to overwrite files without that
marker unless ``refresh=True``.
"""

from __future__ import annotations

import os
from pathlib import Path

from cogvault.version import __version__

_MANAGED_MARKER_PREFIX = "# cogvault: managed v"
_TEMPLATES_DIR = Path(__file__).parent / "templates"


def claude_home() -> Path:
    """Return the path to ~/.claude (or the override from $CLAUDE_HOME)."""
    return Path(os.environ.get("CLAUDE_HOME") or Path.home() / ".claude")


def _target_subdir(category: str) -> str:
    """Map template category -> ~/.claude subpath."""
    return {
        "agents": "agents",
        "skills": "skills/cogvault",
        "commands": "commands/cogvault",
    }[category]


def _enumerate_templates() -> list[tuple[str, Path]]:
    """Return ``[(category, source_path), ...]`` for all bundled templates."""
    out: list[tuple[str, Path]] = []
    for category in ("agents", "skills", "commands"):
        src_dir = _TEMPLATES_DIR / category
        if not src_dir.exists():
            continue
        for f in sorted(src_dir.glob("*.md")):
            out.append((category, f))
    return out


def _has_managed_marker(text: str) -> bool:
    first = text.splitlines()[0] if text else ""
    return first.startswith(_MANAGED_MARKER_PREFIX)


def write_all_artifacts(refresh: bool = False) -> dict:
    """Write all cogvault templates into ~/.claude/.

    Files that exist without the managed marker are preserved (unless
    ``refresh=True``). Returns ``{"written": [...], "skipped": [...],
    "would_overwrite": [...]}``.
    """
    home = claude_home()
    written: list[str] = []
    skipped: list[str] = []
    would_overwrite: list[str] = []
    marker_line = f"{_MANAGED_MARKER_PREFIX}{__version__}\n"
    for category, src in _enumerate_templates():
        dst = home / _target_subdir(category) / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        source_text = src.read_text(encoding="utf-8")
        full_text = marker_line + source_text
        if dst.exists():
            existing = dst.read_text(encoding="utf-8")
            if not _has_managed_marker(existing) and not refresh:
                would_overwrite.append(str(dst))
                continue
            if existing == full_text:
                skipped.append(str(dst))
                continue
        dst.write_text(full_text, encoding="utf-8")
        written.append(str(dst))
    return {
        "written": written,
        "skipped": skipped,
        "would_overwrite": would_overwrite,
    }
