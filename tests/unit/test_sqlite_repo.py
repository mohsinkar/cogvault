from cogvault.storage.sqlite_repo import VaultRepo


def test_insert_source_and_chunk_roundtrip(tmp_path):
    repo = VaultRepo(tmp_path / "v.db")
    repo.init()
    sid = repo.upsert_source(path="/x/a.pdf", content_hash="h1", bytes=100, format="pdf")
    repo.insert_chunk(source_id=sid, seq=0, text="hello world", token_count=2)
    rows = repo.list_chunks_for_source(sid)
    assert len(rows) == 1
    assert rows[0]["text"] == "hello world"


def test_fts_search_finds_chunk(tmp_path):
    repo = VaultRepo(tmp_path / "v.db")
    repo.init()
    sid = repo.upsert_source("/x/b.pdf", "h2", 10, "pdf")
    repo.insert_chunk(sid, 0, "the quick brown fox", 4)
    hits = repo.fts_search("quick", limit=5)
    assert len(hits) == 1
    assert "quick" in hits[0]["text"]


def test_upsert_source_dedupe_by_hash(tmp_path):
    repo = VaultRepo(tmp_path / "v.db")
    repo.init()
    sid1 = repo.upsert_source("/x/a.pdf", "samehash", 100, "pdf")
    sid2 = repo.upsert_source("/x/a.pdf", "samehash", 100, "pdf")
    assert sid1 == sid2
