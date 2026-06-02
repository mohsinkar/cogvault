"""Codex CLI runner adapter.

Same execution shape as :class:`ClaudeCliRunner` — subprocess + stdin prompt
+ stdout JSON — but invokes the locally installed ``codex`` binary. Reuses
the helpers on :class:`ClaudeCliRunner` by composition.

Codex CLI doesn't share Claude Code's ``--json-schema`` / ``--tools`` /
``--output-format`` flag surface, so structured-output mode is disabled
here; structured personas degrade to bare prompt + JSON extraction.
"""

from __future__ import annotations

from cogvault.runners.claude_cli import ClaudeCliRunner


class CodexCliRunner(ClaudeCliRunner):
    """Run agent tasks through the locally installed ``codex`` CLI."""

    name = "codex-cli"
    supports_structured_output_mode: bool = False

    def __init__(self, *, bin_path: str = "codex") -> None:
        super().__init__(bin_path=bin_path)
