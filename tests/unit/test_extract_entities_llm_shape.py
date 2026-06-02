"""End-to-end smoke that LLM-shaped entities actually persist (v0.1.3 #5j).

Pre-v0.1.3 the persistence layer in ``cli/entities.py`` only read the
ScriptRunner shape (``canonical`` + narrow kind set), so ClaudeCliRunner
output -- which uses ``canonical_name`` + the full entity_set_v1 enum --
was silently dropped: ``extract-entities`` reported ``entities_added=0``
even when claude returned 5 valid entities.

This test mocks the claude subprocess to return entity_set_v1-shaped JSON
and asserts ``entities_added > 0`` after extraction.
"""

from __future__ import annotations

import json

from typer.testing import CliRunner

from cogvault.__main__ import app
from cogvault.cli.entities import extract_entities_for_vault
from cogvault.paths import vault_dir
from cogvault.storage.sqlite_repo import VaultRepo

cli_runner = CliRunner()


class _FakeCompleted:
    def __init__(self, returncode=0, stdout=b"", stderr=b""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def _fake_envelope(payload: dict) -> bytes:
    return json.dumps(
        {
            "subtype": "result",
            "is_error": False,
            "structured_output": payload,
        }
    ).encode("utf-8")


def test_extract_persists_claude_canonical_name_entities(tmp_path, monkeypatch):
    """Mock claude returning ``canonical_name``-shaped entities; assert they
    end up in SQLite via _normalize_entity."""
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))

    # init + create vault via CLI to set up directories correctly.
    r0 = cli_runner.invoke(app, ["init"])
    assert r0.exit_code == 0, r0.output
    r1 = cli_runner.invoke(app, ["vault", "create", "llm"])
    assert r1.exit_code == 0, r1.output

    # Seed one chunk.
    vd = vault_dir("llm")
    repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
    repo.init()
    sid = repo.upsert_source("/x/a.md", "h1", 100, "md")
    repo.insert_chunk(sid, 0, "Jane Doe leads ACME Corporation on Project Apollo.", 10)

    # Force codex unavailable; mock claude's invoke to return the LLM-shaped
    # entity payload directly. We patch the runner's invoke (rather than the
    # subprocess) so this test is decoupled from claude_cli's envelope-parsing
    # logic and focused purely on the normalization-at-persistence boundary
    # this fix is about.
    from cogvault.runners.base import RunnerResult

    monkeypatch.setattr(
        "cogvault.runners.codex_cli.CodexCliRunner.available",
        lambda self: False,
    )
    monkeypatch.setattr(
        "cogvault.runners.claude_cli.ClaudeCliRunner.available",
        lambda self: True,
    )

    llm_payload = {
        "entities": [
            {
                "kind": "person",
                "canonical_name": "Jane Doe",
                "chunk_indices": [0],
                "confidence": 0.95,
                "attributes": {"role": "lead"},
                "aliases": [],
            },
            {
                "kind": "organization",
                "canonical_name": "ACME Corporation",
                "chunk_indices": [0],
                "confidence": 0.9,
                "attributes": {},
                "aliases": ["ACME"],
            },
            {
                "kind": "project",
                "canonical_name": "Project Apollo",
                "chunk_indices": [0],
                "confidence": 0.85,
                "attributes": {},
                "aliases": ["Apollo"],
            },
        ]
    }

    # Capture requests so we can assert the v0.1.4 wiring: each
    # RunnerRequest must carry the rendered prompt + system_prompt + the
    # named schema so claude-cli actually invokes structured-output mode
    # instead of falling back to a bare-chat session against raw chunk text.
    captured: list = []

    def _fake_invoke(self, req):
        captured.append(req)
        if req.persona == "entity_extractor":
            return RunnerResult(output=llm_payload, runner=self.name, duration_ms=1)
        # Edge inferrer: return empty edges so we don't second-guess that path.
        return RunnerResult(output={"edges": []}, runner=self.name, duration_ms=1)

    monkeypatch.setattr("cogvault.runners.claude_cli.ClaudeCliRunner.invoke", _fake_invoke)

    summary = extract_entities_for_vault("llm", script_only=False)

    # The whole point: claude-shaped output must persist.
    assert summary["entities_added"] >= 3, summary

    ents = repo.list_entities()
    canonicals = {(e["kind"], e["canonical"]) for e in ents}
    assert ("person", "Jane Doe") in canonicals, canonicals
    # 'organization' from claude must be folded to 'org' by _normalize_entity.
    assert ("org", "ACME Corporation") in canonicals, canonicals
    assert ("project", "Project Apollo") in canonicals, canonicals

    # v0.1.4 #5k: the persona definition (system_prompt + rendered template +
    # schema name) must be wired into RunnerRequest. Pre-v0.1.4 the request
    # was just {"text": chunk_text} -- claude saw a bare chat turn and
    # responded conversationally, persisting 0 entities.
    ent_reqs = [r for r in captured if r.persona == "entity_extractor"]
    assert ent_reqs, "expected entity_extractor invocations"
    first = ent_reqs[0]
    assert first.input.get("expected_output_schema") == "entity_set_v1"
    assert first.input.get("system_prompt"), "system_prompt must be set"
    assert "Jane Doe leads ACME" in first.input.get("prompt", ""), (
        "rendered user_template must include the chunk text via chunks_block"
    )
    # raw text preserved so ScriptRunner fallback still works
    assert first.input.get("text") == "Jane Doe leads ACME Corporation on Project Apollo."
    # the loaded schema dict must be attached so claude-cli's inline-schema
    # path fires (takes precedence over expected_output_schema lookup).
    assert isinstance(first.schema, dict) and first.schema.get("required")
