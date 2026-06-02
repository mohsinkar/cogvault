from cogvault.retrieval.graph_walk import graph_walk, seed_entity_ids_from_text
from cogvault.storage.sqlite_repo import VaultRepo


def test_graph_walk_collects_evidence_chunks(tmp_path):
    db = tmp_path / "v.db"
    repo = VaultRepo(db)
    repo.init()
    sid = repo.upsert_source("/x.md", "h", 10, "md")
    cid = repo.insert_chunk(sid, 0, "Jane Doe joined ACME.", 4)
    a = repo.upsert_entity("person", "Jane Doe")
    b = repo.upsert_entity("org", "ACME")
    repo.insert_edge(a, b, "works-at", evidence_chunk_id=cid)
    chunks = graph_walk(db, seed_entity_ids=[a], hops=1, k=5)
    assert len(chunks) == 1
    assert chunks[0]["chunk_id"] == cid
    assert "Jane Doe" in chunks[0]["text"]


def test_seed_entity_ids_from_text(tmp_path):
    db = tmp_path / "v.db"
    repo = VaultRepo(db)
    repo.init()
    a = repo.upsert_entity("person", "Jane Doe")
    repo.upsert_entity("org", "ACME")
    assert seed_entity_ids_from_text(db, "tell me about Jane Doe") == [a]
