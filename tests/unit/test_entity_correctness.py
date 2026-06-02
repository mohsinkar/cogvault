"""Tests for v0.1.1 entity-extraction correctness fixes (#5e, #5f, #5g)."""

import numpy as np
from typer.testing import CliRunner

from cogvault.__main__ import app
from cogvault.cli.entities import extract_entities_for_vault
from cogvault.paths import vault_dir
from cogvault.storage.registry import Registry
from cogvault.storage.sqlite_repo import VaultRepo

runner = CliRunner()


class _StubEmbedder:
    def __init__(self, *a, **kw):
        self.dim = 4
        self.batch_size = 32

    def embed(self, texts):
        return [np.zeros(4, dtype="float32") for _ in texts]


# ------------------------- #5e: ingest registers vault -------------------------


def test_ingest_registers_vault_without_explicit_create(tmp_path, monkeypatch):
    """`cogvault ingest` should self-register the target vault in registry.json.

    Pre-fix: only `vault create` registered. Users who skipped that step got
    a populated on-disk vault that didn't show up in `vault list` / doctor.
    """
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    monkeypatch.setattr("cogvault.ingest.pipeline.Embedder", _StubEmbedder)
    runner.invoke(app, ["init"])

    src = tmp_path / "doc.md"
    src.write_text("Jane Doe joined ACME in 2024.\n", encoding="utf-8")

    from cogvault.ingest.pipeline import ingest_path

    ingest_path(src, "fresh-vault", workers=1)

    reg = Registry.load()
    names = [v["name"] for v in reg.vaults()]
    assert "fresh-vault" in names


def test_ingest_register_is_idempotent(tmp_path, monkeypatch):
    """Re-ingesting into the same vault must not duplicate the registry row."""
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    monkeypatch.setattr("cogvault.ingest.pipeline.Embedder", _StubEmbedder)
    runner.invoke(app, ["init"])
    src = tmp_path / "doc.md"
    src.write_text("Hello world.\n", encoding="utf-8")

    from cogvault.ingest.pipeline import ingest_path

    ingest_path(src, "v1", workers=1)
    ingest_path(src, "v1", workers=1)

    reg = Registry.load()
    matches = [v for v in reg.vaults() if v["name"] == "v1"]
    assert len(matches) == 1


# ------------------------- #5f: edges carry chunk_id -------------------------


def test_edges_record_evidence_chunk_id(tmp_path, monkeypatch):
    """ScriptRunner edges must have evidence_chunk_id set to the chunk they came from."""
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    runner.invoke(app, ["init"])
    runner.invoke(app, ["vault", "create", "evid"])

    vd = vault_dir("evid")
    repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
    repo.init()
    sid = repo.upsert_source("/x/a.md", "h1", 100, "md")
    # Two chunks each with multiple capitalized names so script_runner
    # extracts entities + co-occurrence edges per chunk.
    cid_a = repo.insert_chunk(sid, 0, "Jane Doe met John Smith at ACME headquarters.", 8)
    cid_b = repo.insert_chunk(sid, 1, "Alice Brown joined OPENAI in 2024.", 7)

    extract_entities_for_vault("evid", script_only=True, batch_size=10)

    edges = repo.list_edges()
    assert edges, "expected at least one edge"
    chunk_ids_seen = {e["evidence_chunk_id"] for e in edges}
    # Every edge must carry a non-null chunk id.
    assert None not in chunk_ids_seen, (
        f"all edges should have evidence_chunk_id; saw: {chunk_ids_seen}"
    )
    # And they must point at real chunks from the vault.
    assert chunk_ids_seen.issubset({cid_a, cid_b}), chunk_ids_seen


# ------------------------- #5g: canonical normalization -------------------------


def test_upsert_entity_normalizes_whitespace(tmp_path):
    """Canonicals with embedded \\n / \\t / multi-space must collapse to one space."""
    repo = VaultRepo(tmp_path / "v.db")
    repo.init()
    eid = repo.upsert_entity("person", "Test\n\nData", aliases=["x"])
    assert eid > 0

    rows = repo.list_entities()
    assert len(rows) == 1
    assert rows[0]["canonical"] == "Test Data"
    assert "\n" not in rows[0]["canonical"]


def test_upsert_entity_rejects_degenerate(tmp_path):
    """Empty / 1-char canonicals must be rejected with sentinel -1."""
    repo = VaultRepo(tmp_path / "v.db")
    repo.init()
    assert repo.upsert_entity("person", "") == -1
    assert repo.upsert_entity("person", "   ") == -1
    assert repo.upsert_entity("person", "A") == -1
    assert repo.upsert_entity("person", "\n\t  ") == -1
    assert repo.list_entities() == []


def test_script_runner_person_regex_does_not_span_paragraphs(tmp_path):
    """Person canonicals from script_runner must not contain newlines.

    Regression test for graph.json entity #2: canonical "Test Data\\n\\nDrag".
    """
    text = "This document covers Test Data.\n\nDrag Drop is a separate concept entirely.\n"
    from cogvault.runners.base import RunnerRequest
    from cogvault.runners.script_runner import ScriptRunner

    r = ScriptRunner()
    res = r.invoke(RunnerRequest(persona="entity_extractor", input={"text": text}))
    assert res.error is None, res.error
    ents = (res.output or {}).get("entities", [])
    for e in ents:
        assert "\n" not in e["canonical"], f"person regex spanned paragraph: {e['canonical']!r}"
