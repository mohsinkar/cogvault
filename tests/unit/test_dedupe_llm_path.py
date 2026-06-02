"""Test for v0.1.5 #5l: dedupe LLM path actually reaches claude.

Pre-v0.1.5 the CLI defaulted ``--script-only`` to True, so even though
the persona registry, dispatch.build_request, and schema were all
correctly wired, the CLI never constructed a pool containing
ClaudeCliRunner -- making the bug invisible to anything except a live
smoke test.

This test mocks ClaudeCliRunner's invoke to assert two things at once:
  1. Without ``--script-only``, the CLI must reach ClaudeCliRunner
     (proves the default flip took effect).
  2. The RunnerRequest must carry the rendered ``entities_block`` plus
     the persona's system_prompt + schema_name (proves dispatch wiring
     stayed correct).

A regression here would mean the v0.1.5 fix has rotted.
"""

import orjson
from typer.testing import CliRunner

from cogvault.__main__ import app
from cogvault.paths import vault_dir
from cogvault.runners.base import RunnerResult
from cogvault.storage.sqlite_repo import VaultRepo

runner = CliRunner()


def test_dedupe_default_reaches_claude_with_persona_wiring(monkeypatch):
    runner.invoke(app, ["init"])
    runner.invoke(app, ["vault", "create", "llmdup"])
    repo = VaultRepo(vault_dir("llmdup") / ".cogvault" / "db.sqlite")
    repo.init()
    a = repo.upsert_entity("org", "Acme")
    b = repo.upsert_entity("org", "Acme Inc")

    # Force codex unavailable so claude is selected first.
    monkeypatch.setattr("cogvault.runners.codex_cli.CodexCliRunner.available", lambda self: False)
    monkeypatch.setattr("cogvault.runners.claude_cli.ClaudeCliRunner.available", lambda self: True)

    captured: list = []

    def _fake_invoke(self, req):
        captured.append(req)
        return RunnerResult(
            output={
                "proposals": [
                    {
                        "keeper_id": b,
                        "drop_id": a,
                        "score": 0.95,
                        "rationale": "Acme is the short form of Acme Inc",
                    }
                ]
            },
            runner=self.name,
            duration_ms=1,
        )

    monkeypatch.setattr("cogvault.runners.claude_cli.ClaudeCliRunner.invoke", _fake_invoke)

    # NOTE: no --script-only flag -- proves the v0.1.5 default flip.
    r = runner.invoke(app, ["dedupe", "--vault", "llmdup", "--auto"])
    assert r.exit_code == 0, r.stdout
    out = orjson.loads(r.stdout)
    assert out["applied"] == 1
    assert out["proposals"][0]["score"] == 0.95
    # the LLM-shaped rationale must survive into the output JSON
    assert "short form" in out["proposals"][0]["rationale"]

    # The persona wiring must have reached claude.
    assert captured, "expected ClaudeCliRunner.invoke to be called"
    req = captured[0]
    assert req.persona == "dedup_proposer"
    assert req.input.get("expected_output_schema") == "dedup_proposals_v1"
    assert req.input.get("system_prompt"), "system_prompt must be set"
    prompt = req.input.get("prompt", "")
    # the rendered entities_block must appear in the prompt with both names
    assert "Acme" in prompt and "Acme Inc" in prompt

    # And the merge must have actually persisted.
    surviving = repo.list_entities()
    assert len(surviving) == 1
    assert surviving[0]["id"] == b
