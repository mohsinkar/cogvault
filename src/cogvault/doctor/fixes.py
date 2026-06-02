"""Doctor auto-fixers.

Each fix takes a :class:`CheckResult` and returns ``True`` if a repair was
applied (regardless of whether it ultimately resolved the symptom — the
next ``doctor`` run is authoritative). Returns ``False`` if no action was
attempted (e.g., the situation is outside the fixer's safe scope).

Only non-destructive repairs belong here. Anything that could delete user
data must be a separate explicit command, not a ``doctor --fix`` action.
"""

from __future__ import annotations

from collections.abc import Callable


def fix_brain_home(check_result) -> bool:
    """Create brain_home if missing."""
    from cogvault.paths import brain_home

    brain_home().mkdir(parents=True, exist_ok=True)
    return True


def fix_claude_artifacts(check_result) -> bool:
    """Re-run the artifact writer (preserves user-edited files)."""
    from cogvault.claude_code.writer import write_all_artifacts

    write_all_artifacts(refresh=False)
    return True


# Map keyed by CheckResult.name -> callable. Anything not in this map is a
# manual fix (the check's `fix_hint` should explain how).
FIX_REGISTRY: dict[str, Callable] = {
    "Brain home": fix_brain_home,
    "Claude artifacts": fix_claude_artifacts,
}
