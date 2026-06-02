import numpy as np

from cogvault.storage.lance_repo import LanceRepo


def test_insert_and_search(tmp_path):
    r = LanceRepo(tmp_path / "lance")
    r.init(dim=4)
    r.upsert(
        [
            {"chunk_id": 1, "vector": np.array([1.0, 0, 0, 0], dtype="float32"), "source_id": 10},
            {"chunk_id": 2, "vector": np.array([0, 1.0, 0, 0], dtype="float32"), "source_id": 10},
        ]
    )
    hits = r.search(np.array([1.0, 0, 0, 0], dtype="float32"), k=2)
    assert hits[0]["chunk_id"] == 1


def test_count(tmp_path):
    r = LanceRepo(tmp_path / "lance")
    r.init(dim=4)
    r.upsert(
        [{"chunk_id": i, "vector": np.zeros(4, dtype="float32"), "source_id": 0} for i in range(5)]
    )
    assert r.count() == 5
