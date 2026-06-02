import os
import time

import numpy as np
import pytest

from cogvault.retrieval.fts import fts_search
from cogvault.retrieval.hybrid import fuse
from cogvault.retrieval.vector import vector_search


@pytest.mark.skipif(not os.environ.get("COGVAULT_PERF"), reason="perf gated")
def test_cold_hybrid_under_800ms(perf_vault_db):
    db = perf_vault_db["db"]
    lance = perf_vault_db["lance"]
    query_vec = np.zeros(4, dtype="float32")
    query_vec[0] = 1.0
    t0 = time.perf_counter()
    rv = vector_search(db, lance, query_vec, k=12)
    rf = fts_search(db, "topic", k=12)
    _ = fuse({"vector": rv, "fts": rf}, {"vector": 0.55, "fts": 0.35}, k=12)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    assert elapsed_ms < 800, f"hybrid took {elapsed_ms:.1f}ms"
