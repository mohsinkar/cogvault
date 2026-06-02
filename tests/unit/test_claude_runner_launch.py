"""Launch-prefix resolution tests for ClaudeCliRunner.

Regression coverage for the Windows bug where ``claude``/``codex`` are
installed as ``.cmd`` shims that ``CreateProcess`` cannot execute directly.
``shutil.which`` finds the ``.cmd`` (via PATHEXT) but
``subprocess.run(["claude", ...])`` raises ``FileNotFoundError`` because only
``.exe`` is auto-resolved -- so the runner must resolve the real path and route
``.cmd``/``.bat`` batch shims through ``cmd /c``.

No real subprocess invocation -- ``shutil.which`` and ``subprocess.run`` are
stubbed so the test is deterministic on any platform. We deliberately do NOT
monkeypatch ``os.name`` (that corrupts ``pathlib`` process-wide); the wrap
decision keys off the resolved file extension instead.
"""

from __future__ import annotations

from cogvault.runners import claude_cli as claude_cli_mod
from cogvault.runners.base import RunnerRequest
from cogvault.runners.claude_cli import ClaudeCliRunner


class _FakeCompleted:
    def __init__(self, returncode: int = 0, stdout: bytes = b"", stderr: bytes = b""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def _record_run(recorder, *, returncode=0, stdout=b"1.0.0\n"):
    def _run(argv, *a, **kw):
        recorder["argv"] = argv
        return _FakeCompleted(returncode=returncode, stdout=stdout)

    return _run


# ---- _launch_prefix -------------------------------------------------------


def test_launch_prefix_wraps_cmd_shim_via_cmd_c(monkeypatch):
    monkeypatch.setattr(
        claude_cli_mod.shutil, "which", lambda _: r"C:\Program Files\nodejs\claude.CMD"
    )
    assert ClaudeCliRunner()._launch_prefix() == [
        "cmd",
        "/c",
        r"C:\Program Files\nodejs\claude.CMD",
    ]


def test_launch_prefix_wraps_bat_shim_via_cmd_c(monkeypatch):
    monkeypatch.setattr(claude_cli_mod.shutil, "which", lambda _: r"C:\tools\claude.bat")
    assert ClaudeCliRunner()._launch_prefix() == ["cmd", "/c", r"C:\tools\claude.bat"]


def test_launch_prefix_uses_resolved_path_directly_for_unix_binary(monkeypatch):
    monkeypatch.setattr(claude_cli_mod.shutil, "which", lambda _: "/usr/local/bin/claude")
    assert ClaudeCliRunner()._launch_prefix() == ["/usr/local/bin/claude"]


def test_launch_prefix_uses_resolved_exe_directly(monkeypatch):
    # A real .exe must NOT be wrapped in cmd /c.
    monkeypatch.setattr(claude_cli_mod.shutil, "which", lambda _: r"C:\bin\claude.exe")
    assert ClaudeCliRunner()._launch_prefix() == [r"C:\bin\claude.exe"]


def test_launch_prefix_returns_none_when_binary_missing(monkeypatch):
    monkeypatch.setattr(claude_cli_mod.shutil, "which", lambda _: None)
    assert ClaudeCliRunner()._launch_prefix() is None


# ---- available() wiring ---------------------------------------------------


def test_available_invokes_cmd_shim_through_cmd_c(monkeypatch):
    rec: dict = {}
    monkeypatch.setattr(claude_cli_mod.shutil, "which", lambda _: r"C:\n\claude.CMD")
    monkeypatch.setattr(claude_cli_mod.subprocess, "run", _record_run(rec))

    assert ClaudeCliRunner().available() is True
    assert rec["argv"][:3] == ["cmd", "/c", r"C:\n\claude.CMD"]
    assert rec["argv"][-1] == "--version"


# ---- invoke() wiring ------------------------------------------------------


def test_invoke_launches_cmd_shim_through_cmd_c(monkeypatch):
    rec: dict = {}
    monkeypatch.setattr(claude_cli_mod.shutil, "which", lambda _: r"C:\n\claude.CMD")
    monkeypatch.setattr(claude_cli_mod.subprocess, "run", _record_run(rec, stdout=b"hello"))

    req = RunnerRequest(persona="chat", input={"prompt": "hi"})
    result = ClaudeCliRunner().invoke(req)

    assert result.error is None
    assert rec["argv"][:3] == ["cmd", "/c", r"C:\n\claude.CMD"]
