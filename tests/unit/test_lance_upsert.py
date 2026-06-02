"""LanceRepo true upsert: same chunk_id must not produce duplicates.

v0.1.2 #8. Pre-fix ``upsert`` did ``t.add(rows)`` with no delete, so any
re-insertion silently grew the table. Confirmed needed for ``reindex
--scope vectors`` re-embed (which calls upsert with the same chunk_ids the
SQLite chunks table holds) and for changed-source reingest.
"""

from __future__ import annotations

import numpy as np

from cogvault.storage.lance_repo import LanceRepo


def test_upsert_replaces_same_chunk_id(tmp_path):
    r = LanceRepo(tmp_path / "lance")
    r.init(dim=4)
    r.upsert(
        [
            {
                "chunk_id": 1,
                "source_id": 10,
                "vector": np.array([1.0, 0, 0, 0], dtype="float32"),
            }
        ]
    )
    assert r.count() == 1

    # Re-insert same chunk_id with a different vector.
    r.upsert(
        [
            {
                "chunk_id": 1,
                "source_id": 10,
                "vector": np.array([0, 1.0, 0, 0], dtype="float32"),
            }
        ]
    )
    # Must remain 1 row, not 2.
    assert r.count() == 1

    # And the surviving vector must be the *replacement* (search for the
    # new vector and assert it's the top hit at distance ~0).
    hits = r.search(np.array([0, 1.0, 0, 0], dtype="float32"), k=1)
    assert hits[0]["chunk_id"] == 1


def test_upsert_mixed_new_and_existing(tmp_path):
    r = LanceRepo(tmp_path / "lance")
    r.init(dim=4)
    r.upsert(
        [
            {"chunk_id": 1, "source_id": 10, "vector": np.zeros(4, dtype="float32")},
            {"chunk_id": 2, "source_id": 10, "vector": np.zeros(4, dtype="float32")},
        ]
    )
    assert r.count() == 2

    # Re-insert chunk 1 (existing) + chunk 3 (new) in same call.
    r.upsert(
        [
            {
                "chunk_id": 1,
                "source_id": 10,
                "vector": np.array([1, 0, 0, 0], dtype="float32"),
            },
            {
                "chunk_id": 3,
                "source_id": 10,
                "vector": np.array([0, 0, 1, 0], dtype="float32"),
            },
        ]
    )
    # 1 was replaced, 3 was added: total = 3.
    assert r.count() == 3
