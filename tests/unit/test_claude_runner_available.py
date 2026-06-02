"""Available() probe tests for ClaudeCliRunner.

No real subprocess invocation — we mock ``shutil.which`` and
``subprocess.run`` so the test runs whether or not ``claude`` is installed.
"""

from __future__ import annotations

import subprocess

from cogvault.runners import claude_cli as claude_cli_mod
from cogvault.runners.claude_cli import ClaudeCliRunner


class _FakeCompleted:
    def __init__(self, returncode: int = 0, stdout: bytes = b"", stderr: bytes = b""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def test_available_returns_true_when_which_and_version_succeed(monkeypatch):
    monkeypatch.setattr(claude_cli_mod.shutil, "which", lambda _: "/usr/bin/claude")
    monkeypatch.setattr(
        claude_cli_mod.subprocess,
        "run",
        lambda *a, **kw: _FakeCompleted(returncode=0, stdout=b"1.0.0\n"),
    )
    assert ClaudeCliRunner().available() is True


def test_available_returns_false_when_binary_missing(monkeypatch):
    monkeypatch.setattr(claude_cli_mod.shutil, "which", lambda _: None)

    # subprocess.run should never be called when which() returns None.
    def _never(*a, **kw):  # pragma: no cover - guard
        raise AssertionError("subprocess.run should not be invoked")

    monkeypatch.setattr(claude_cli_mod.subprocess, "run", _never)
    assert ClaudeCliRunner().available() is False


def test_available_returns_false_when_version_nonzero(monkeypatch):
    monkeypatch.setattr(claude_cli_mod.shutil, "which", lambda _: "/usr/bin/claude")
    monkeypatch.setattr(
        claude_cli_mod.subprocess,
        "run",
        lambda *a, **kw: _FakeCompleted(returncode=1, stderr=b"boom"),
    )
    assert ClaudeCliRunner().available() is False


def test_available_returns_false_on_timeout(monkeypatch):
    monkeypatch.setattr(claude_cli_mod.shutil, "which", lambda _: "/usr/bin/claude")

    def _raise(*a, **kw):
        raise subprocess.TimeoutExpired(cmd="claude", timeout=5.0)

    monkeypatch.setattr(claude_cli_mod.subprocess, "run", _raise)
    assert ClaudeCliRunner().available() is False


def test_available_returns_false_on_filenotfound(monkeypatch):
    monkeypatch.setattr(claude_cli_mod.shutil, "which", lambda _: "/usr/bin/claude")

    def _raise(*a, **kw):
        raise FileNotFoundError("claude")

    monkeypatch.setattr(claude_cli_mod.subprocess, "run", _raise)
    assert ClaudeCliRunner().available() is False


def test_runner_name_is_claude_cli():
    assert ClaudeCliRunner().name == "claude-cli"
