"""Unit tests for the entity browser + entity evidence endpoints."""

from __future__ import annotations

import sqlite3

import pytest

from cogvault.dashboard import data
from cogvault.paths import vault_dir
from cogvault.storage.registry import Registry
from cogvault.storage.sqlite_schema import init_db


def _seed_entities_vault(name: str = "kg"):
    """Seed a vault with 5 entities, several edges, and chunks.

    Layout:
      e1 person   Alice    (high degree, multiple aliases)
      e2 person   Bob
      e3 org      Acme Corp
      e4 project  Phoenix
      e5 concept  Security

    Edges (all valid):
      Alice -- works_at -> Acme   (evidence: chunk c1)
      Alice -- knows    -> Bob    (evidence: chunk c2)
      Bob   -- works_at -> Acme   (evidence: chunk c1)
      Acme  -- owns     -> Phoenix(evidence: chunk c3)
      Phoenix-- about   -> Security (no evidence)
    """
    reg = Registry.load()
    reg.add_vault(name, archetype="general")
    vd = vault_dir(name)
    db = vd / ".cogvault" / "db.sqlite"
    init_db(db)
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "INSERT INTO sources(path, content_hash, archetype, ingested_at, bytes, format) "
            "VALUES ('/notes/alice.md', 'h1', 'general', '2026-05-26T10:00:00+00:00', 100, 'md')"
        )
        sid = conn.execute("SELECT id FROM sources WHERE path='/notes/alice.md'").fetchone()[0]
        for seq, body in enumerate(
            ["Alice works at Acme.", "Alice knows Bob.", "Acme owns Phoenix."]
        ):
            conn.execute(
                "INSERT INTO chunks(source_id, seq, text, token_count) VALUES (?,?,?,?)",
                (sid, seq, body, len(body.split())),
            )
        c_ids = [r[0] for r in conn.execute("SELECT id FROM chunks ORDER BY seq")]

        ent_rows = [
            ("person", "Alice", "alice,A. Smith"),
            ("person", "Bob", ""),
            ("org", "Acme Corp", "Acme"),
            ("project", "Phoenix", ""),
            ("concept", "Security", ""),
        ]
        for kind, canonical, aliases in ent_rows:
            conn.execute(
                "INSERT INTO entities(kind, canonical, aliases, first_seen) "
                "VALUES (?, ?, ?, '2026-05-26T10:00:00+00:00')",
                (kind, canonical, aliases),
            )
        ids = {row[1]: row[0] for row in conn.execute("SELECT id, canonical FROM entities")}
        edges = [
            (ids["Alice"], ids["Acme Corp"], "works_at", c_ids[0]),
            (ids["Alice"], ids["Bob"], "knows", c_ids[1]),
            (ids["Bob"], ids["Acme Corp"], "works_at", c_ids[0]),
            (ids["Acme Corp"], ids["Phoenix"], "owns", c_ids[2]),
            (ids["Phoenix"], ids["Security"], "about", None),
        ]
        for src, dst, kind, evi in edges:
            conn.execute(
                "INSERT INTO edges(src_entity_id, dst_entity_id, kind, evidence_chunk_id, valid_from) "
                "VALUES (?, ?, ?, ?, '2026-05-26T10:00:00+00:00')",
                (src, dst, kind, evi),
            )
        conn.commit()
    finally:
        conn.close()
    return ids, c_ids


# ---- entity browser -------------------------------------------------------


def test_get_vault_entities_unknown_vault(isolated_brain_home):
    with pytest.raises(data.VaultNotFoundError):
        data.get_vault_entities("nope")


def test_get_vault_entities_empty_when_no_db(isolated_brain_home):
    Registry.load().add_vault("ghost")
    out = data.get_vault_entities("ghost")
    assert out["entities"] == []
    assert out["total"] == 0
    assert out["kinds"] == []


def test_get_vault_entities_returns_all_and_degrees(isolated_brain_home):
    ids, _ = _seed_entities_vault()
    out = data.get_vault_entities("kg")
    assert out["total"] == 5
    assert {e["canonical"] for e in out["entities"]} == {
        "Alice",
        "Bob",
        "Acme Corp",
        "Phoenix",
        "Security",
    }
    by_canon = {e["canonical"]: e for e in out["entities"]}
    # Acme Corp has 3 edges (2 incoming + 1 outgoing), Alice has 2, Phoenix 2,
    # Bob 2, Security 1.
    assert by_canon["Acme Corp"]["degree"] == 3
    assert by_canon["Alice"]["degree"] == 2
    assert by_canon["Bob"]["degree"] == 2
    assert by_canon["Phoenix"]["degree"] == 2
    assert by_canon["Security"]["degree"] == 1
    # Sorted by degree desc -> first entity should be Acme.
    assert out["entities"][0]["canonical"] == "Acme Corp"
    # Aliases roundtripped as list.
    assert by_canon["Alice"]["aliases"] == ["alice", "A. Smith"]
    # Kinds aggregate present.
    kinds = {k["kind"]: k["count"] for k in out["kinds"]}
    assert kinds == {"person": 2, "org": 1, "project": 1, "concept": 1}


def test_get_vault_entities_kind_filter(isolated_brain_home):
    _seed_entities_vault()
    out = data.get_vault_entities("kg", kind="person")
    assert {e["canonical"] for e in out["entities"]} == {"Alice", "Bob"}
    assert out["total"] == 2


def test_get_vault_entities_search_matches_alias(isolated_brain_home):
    _seed_entities_vault()
    # 'acme' should match both the org canonical and Alice via no alias hit.
    out = data.get_vault_entities("kg", search="acme")
    canon = {e["canonical"] for e in out["entities"]}
    assert "Acme Corp" in canon  # matches canonical
    # Alias-only match: search "A. Smith" should find Alice.
    out2 = data.get_vault_entities("kg", search="a. smith")
    assert {e["canonical"] for e in out2["entities"]} == {"Alice"}


def test_get_vault_entities_pagination(isolated_brain_home):
    _seed_entities_vault()
    page1 = data.get_vault_entities("kg", limit=2, offset=0)
    page2 = data.get_vault_entities("kg", limit=2, offset=2)
    page3 = data.get_vault_entities("kg", limit=2, offset=4)
    assert len(page1["entities"]) == 2
    assert len(page2["entities"]) == 2
    assert len(page3["entities"]) == 1
    assert page1["total"] == page2["total"] == page3["total"] == 5
    assert {e["id"] for e in page1["entities"]}.isdisjoint({e["id"] for e in page2["entities"]})


# ---- entity evidence ------------------------------------------------------


def test_get_entity_evidence_unknown_vault(isolated_brain_home):
    with pytest.raises(data.VaultNotFoundError):
        data.get_entity_evidence("nope", 1)


def test_get_entity_evidence_missing_entity(isolated_brain_home):
    _seed_entities_vault()
    out = data.get_entity_evidence("kg", 9999)
    assert out["entity"] is None
    assert out["edges"] == []
    assert out["chunks"] == []


def test_get_entity_evidence_returns_edges_and_chunks(isolated_brain_home):
    ids, c_ids = _seed_entities_vault()
    out = data.get_entity_evidence("kg", ids["Alice"])
    assert out["entity"]["canonical"] == "Alice"
    # Alice touches 2 edges (Alice->Acme, Alice->Bob).
    assert len(out["edges"]) == 2
    kinds = {e["kind"] for e in out["edges"]}
    assert kinds == {"works_at", "knows"}
    # Both edges have evidence -> 2 distinct chunks (c0, c1).
    chunk_ids = {c["id"] for c in out["chunks"]}
    assert chunk_ids == {c_ids[0], c_ids[1]}
    # source_path enriched.
    for ch in out["chunks"]:
        assert ch["source_path"] == "/notes/alice.md"
        assert ch["text"]


def test_get_entity_evidence_for_inbound_only(isolated_brain_home):
    ids, c_ids = _seed_entities_vault()
    # Security is only on the inbound side of 1 edge with no evidence.
    out = data.get_entity_evidence("kg", ids["Security"])
    assert out["entity"]["canonical"] == "Security"
    assert len(out["edges"]) == 1
    assert out["chunks"] == []
