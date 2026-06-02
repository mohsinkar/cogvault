"""When claude is available, RunnerPool must invoke it -- not ScriptRunner.

v0.1.2 #5h. The user-visible symptom that prompted this fix: ``cogvault
extract-entities --vault X`` with claude on PATH was still producing
all-caps file-format regex hits ("CSV", "JSON", "RAG") as 'org'
entities, because the ingest chain hard-coded ``script_only=True`` and
no test verified the pool actually preferred the LLM runner.

We mock the claude binary at the ``subprocess`` / ``shutil`` boundary so
no real claude process is spawned. The test asserts:
  1. RunnerPool calls ClaudeCliRunner first and accepts its result.
  2. ScriptRunner.invoke is never called.
"""

from __future__ import annotations

import json

from cogvault.runners import claude_cli as claude_cli_mod
from cogvault.runners.base import RunnerRequest
from cogvault.runners.claude_cli import ClaudeCliRunner
from cogvault.runners.pool import RunnerPool
from cogvault.runners.script_runner import ScriptRunner


class _FakeCompleted:
    def __init__(self, returncode=0, stdout=b"", stderr=b""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def _fake_envelope(payload: dict) -> bytes:
    """Build the --output-format json envelope claude-code returns."""
    return json.dumps(
        {
            "subtype": "result",
            "is_error": False,
            "structured_output": payload,
        }
    ).encode("utf-8")


def test_pool_invokes_claude_and_skips_script(monkeypatch):
    """Mock claude to return a valid entity_set_v1 payload; assert pool
    picked it and ScriptRunner.invoke was never called."""
    monkeypatch.setattr(claude_cli_mod.shutil, "which", lambda _: "/usr/bin/claude")

    call_counter = {"available": 0, "invoke": 0}

    def _fake_run(argv, **kwargs):
        # available() probes call claude --version. invoke() calls claude
        # with the full structured-flag arglist.
        if len(argv) >= 2 and argv[1] == "--version":
            call_counter["available"] += 1
            return _FakeCompleted(returncode=0, stdout=b"1.0.0\n")
        call_counter["invoke"] += 1
        payload = {
            "entities": [
                {"kind": "person", "canonical": "Jane Doe", "aliases": []},
                {"kind": "org", "canonical": "Acme", "aliases": []},
            ]
        }
        return _FakeCompleted(returncode=0, stdout=_fake_envelope(payload))

    monkeypatch.setattr(claude_cli_mod.subprocess, "run", _fake_run)

    # Spy on ScriptRunner.invoke to prove it's never reached.
    script_called = {"n": 0}
    real_invoke = ScriptRunner.invoke

    def _watch_script_invoke(self, req):
        script_called["n"] += 1
        return real_invoke(self, req)

    monkeypatch.setattr(ScriptRunner, "invoke", _watch_script_invoke)

    pool = RunnerPool([ClaudeCliRunner(), ScriptRunner()])
    res = pool.invoke(
        RunnerRequest(
            persona="entity_extractor",
            input={
                "text": "Jane Doe at Acme.",
                "expected_output_schema": "entity_set_v1",
            },
        )
    )

    assert res.error is None, res.error
    assert res.runner == "claude-cli"
    assert res.output.get("entities"), res.output
    assert script_called["n"] == 0, "ScriptRunner.invoke must NOT be called when claude succeeded"
    assert call_counter["invoke"] >= 1


def test_pool_falls_back_to_script_when_claude_unavailable(monkeypatch):
    """The opposite case: claude not on PATH, pool must fall through."""
    monkeypatch.setattr(claude_cli_mod.shutil, "which", lambda _: None)
    pool = RunnerPool([ClaudeCliRunner(), ScriptRunner()])
    res = pool.invoke(
        RunnerRequest(
            persona="entity_extractor",
            input={"text": "Jane Doe at Acme."},
        )
    )
    assert res.error is None
    assert res.runner == "script"
