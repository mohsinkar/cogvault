"""Unit tests for the dashboard's read-only query endpoint."""

from __future__ import annotations

import sqlite3

import pytest

from cogvault.dashboard import data
from cogvault.paths import vault_dir
from cogvault.storage.registry import Registry
from cogvault.storage.sqlite_schema import init_db


def _seed_query_vault(name: str = "qv"):
    reg = Registry.load()
    reg.add_vault(name, archetype="general")
    vd = vault_dir(name)
    db = vd / ".cogvault" / "db.sqlite"
    init_db(db)
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "INSERT INTO sources(path, content_hash, archetype, ingested_at, bytes, format) "
            "VALUES ('/n.md', 'h', 'general', '2026-05-26T10:00:00+00:00', 100, 'md')"
        )
        sid = conn.execute("SELECT id FROM sources WHERE path='/n.md'").fetchone()[0]
        texts = [
            "Acme uses zero-trust networking and SOC2 controls.",
            "Phoenix project rolled out MFA across staff in 2025.",
            "Quarterly security review covered penetration testing.",
        ]
        for i, t in enumerate(texts):
            conn.execute(
                "INSERT INTO chunks(source_id, seq, text, token_count) VALUES (?,?,?,?)",
                (sid, i, t, len(t.split())),
            )
        conn.commit()
    finally:
        conn.close()


def test_run_query_unknown_vault(isolated_brain_home):
    with pytest.raises(data.VaultNotFoundError):
        data.run_query("nope", "anything")


def test_run_query_no_db_returns_error_envelope(isolated_brain_home):
    Registry.load().add_vault("ghost")
    out = data.run_query("ghost", "anything", mode="fts")
    assert out["mode"] == "fts"
    assert out["results"] == []
    assert "error" in out


def test_run_query_empty_question(isolated_brain_home):
    _seed_query_vault()
    out = data.run_query("qv", "   ", mode="fts")
    assert out["error"] == "empty question"
    assert out["results"] == []


def test_run_query_fts_returns_hits(isolated_brain_home):
    _seed_query_vault()
    out = data.run_query("qv", "security review", mode="fts", k=5)
    assert out["mode"] == "fts"
    assert out["requested_mode"] == "fts"
    assert out["results"]
    # The third chunk explicitly mentions "security review".
    top = out["results"][0]
    assert "security" in top["text"].lower() or "review" in top["text"].lower()
    assert top["source_path"] == "/n.md"
    assert isinstance(top["score"], float)
    assert out["elapsed_ms"] >= 0
    assert out["fallback"] is None


def test_run_query_vector_falls_back_gracefully(isolated_brain_home, monkeypatch):
    """If fastembed/Embedder is unavailable we should degrade to fts, not crash."""
    _seed_query_vault()

    # Force the embedder import path inside data.run_query to raise.
    import sys
    import types

    fake_mod = types.ModuleType("cogvault.ingest.embedder")

    class _Boom:
        def __init__(self, *a, **k):
            raise ImportError("fastembed not installed (simulated)")

    fake_mod.Embedder = _Boom
    monkeypatch.setitem(sys.modules, "cogvault.ingest.embedder", fake_mod)

    out = data.run_query("qv", "security review", mode="vector", k=5)
    assert out["requested_mode"] == "vector"
    assert out["mode"] == "fts"
    assert out["fallback"] is not None
    assert "vector unavailable" in out["fallback"]
    assert out["results"]


def test_run_query_hybrid_without_embedder_falls_back(isolated_brain_home, monkeypatch):
    _seed_query_vault()
    import sys
    import types

    fake_mod = types.ModuleType("cogvault.ingest.embedder")

    class _Boom:
        def __init__(self, *a, **k):
            raise ImportError("fastembed not installed (simulated)")

    fake_mod.Embedder = _Boom
    monkeypatch.setitem(sys.modules, "cogvault.ingest.embedder", fake_mod)

    out = data.run_query("qv", "security review", mode="hybrid", k=5)
    assert out["requested_mode"] == "hybrid"
    assert out["fallback"] is not None
    # With no seeds and no vector, hybrid collapses to fts.
    assert out["mode"] == "fts"
    assert out["results"]


def test_run_query_graph_mode_no_entities(isolated_brain_home):
    _seed_query_vault()
    # No entities seeded -> graph walk has no seeds -> empty results, no crash.
    out = data.run_query("qv", "Phoenix", mode="graph", k=5)
    assert out["mode"] == "graph"
    assert out["requested_mode"] == "graph"
    assert out["results"] == []


def test_run_query_unknown_mode_falls_back_to_hybrid(isolated_brain_home, monkeypatch):
    _seed_query_vault()
    import sys
    import types

    fake_mod = types.ModuleType("cogvault.ingest.embedder")

    class _Boom:
        def __init__(self, *a, **k):
            raise ImportError("simulated")

    fake_mod.Embedder = _Boom
    monkeypatch.setitem(sys.modules, "cogvault.ingest.embedder", fake_mod)

    out = data.run_query("qv", "Phoenix", mode="zztop", k=5)
    assert out["requested_mode"] == "hybrid"
