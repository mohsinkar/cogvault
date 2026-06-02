import numpy as np

from cogvault.retrieval.vector import vector_search
from cogvault.storage.lance_repo import LanceRepo
from cogvault.storage.sqlite_repo import VaultRepo


def test_vector_search_returns_normalized(tmp_path):
    db = tmp_path / "v.db"
    lance = tmp_path / "lance"
    repo = VaultRepo(db)
    repo.init()
    sid = repo.upsert_source("/x.md", "h", 10, "md")
    cid1 = repo.insert_chunk(sid, 0, "hello", 1)
    cid2 = repo.insert_chunk(sid, 1, "world", 1)
    lrepo = LanceRepo(lance)
    lrepo.init(dim=4)
    lrepo.upsert(
        [
            {
                "chunk_id": cid1,
                "source_id": sid,
                "vector": np.array([1.0, 0, 0, 0], dtype="float32"),
            },
            {
                "chunk_id": cid2,
                "source_id": sid,
                "vector": np.array([0, 1.0, 0, 0], dtype="float32"),
            },
        ]
    )
    results = vector_search(db, lance, np.array([1.0, 0, 0, 0], dtype="float32"), k=2)
    assert len(results) >= 1
    top = results[0]
    assert set(top.keys()) >= {"chunk_id", "source_id", "text", "score"}
    assert top["chunk_id"] == cid1
