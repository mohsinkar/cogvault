"""Available() probe tests for CodexCliRunner.

CodexCliRunner inherits ``available()`` from ClaudeCliRunner but probes the
``codex`` binary (different default bin_path) and disables structured-output
mode. No real subprocess invocation — we mock the probe.
"""

from __future__ import annotations

import subprocess

from cogvault.runners import claude_cli as claude_cli_mod
from cogvault.runners.codex_cli import CodexCliRunner


class _FakeCompleted:
    def __init__(self, returncode: int = 0, stdout: bytes = b"", stderr: bytes = b""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def test_available_returns_true_when_which_and_version_succeed(monkeypatch):
    seen_args: list[list[str]] = []

    def fake_which(name):
        # Confirms the probe targets `codex`, not `claude`.
        assert name == "codex"
        return "/usr/bin/codex"

    def fake_run(args, **kw):
        seen_args.append(list(args))
        return _FakeCompleted(returncode=0, stdout=b"codex 0.5\n")

    monkeypatch.setattr(claude_cli_mod.shutil, "which", fake_which)
    monkeypatch.setattr(claude_cli_mod.subprocess, "run", fake_run)

    assert CodexCliRunner().available() is True
    # Launches the resolved path which() returned (not the bare name) so the
    # exact binary found is the one run -- and a .cmd shim would be wrapped.
    assert seen_args and seen_args[0] == ["/usr/bin/codex", "--version"]


def test_available_returns_false_when_binary_missing(monkeypatch):
    monkeypatch.setattr(claude_cli_mod.shutil, "which", lambda _: None)

    def _never(*a, **kw):  # pragma: no cover - guard
        raise AssertionError("subprocess.run should not be invoked")

    monkeypatch.setattr(claude_cli_mod.subprocess, "run", _never)
    assert CodexCliRunner().available() is False


def test_available_returns_false_when_version_nonzero(monkeypatch):
    monkeypatch.setattr(claude_cli_mod.shutil, "which", lambda _: "/usr/bin/codex")
    monkeypatch.setattr(
        claude_cli_mod.subprocess,
        "run",
        lambda *a, **kw: _FakeCompleted(returncode=2, stderr=b"err"),
    )
    assert CodexCliRunner().available() is False


def test_available_returns_false_on_timeout(monkeypatch):
    monkeypatch.setattr(claude_cli_mod.shutil, "which", lambda _: "/usr/bin/codex")

    def _raise(*a, **kw):
        raise subprocess.TimeoutExpired(cmd="codex", timeout=5.0)

    monkeypatch.setattr(claude_cli_mod.subprocess, "run", _raise)
    assert CodexCliRunner().available() is False


def test_runner_name_is_codex_cli():
    assert CodexCliRunner().name == "codex-cli"


def test_structured_output_mode_disabled():
    # Codex CLI doesn't share Claude Code's --json-schema flag surface.
    assert CodexCliRunner.supports_structured_output_mode is False
