from cogvault.retrieval.fts import fts_search
from cogvault.storage.sqlite_repo import VaultRepo


def test_fts_search_returns_normalized(tmp_path):
    db = tmp_path / "v.db"
    repo = VaultRepo(db)
    repo.init()
    sid = repo.upsert_source("/x.md", "h", 10, "md")
    repo.insert_chunk(sid, 0, "the quick brown fox jumps", 5)
    results = fts_search(db, "quick", k=5)
    assert len(results) == 1
    assert set(results[0].keys()) >= {"chunk_id", "source_id", "text", "score"}
    assert "quick" in results[0]["text"]
