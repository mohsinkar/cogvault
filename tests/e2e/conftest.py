import os

import numpy as np
import pytest

from cogvault.storage.lance_repo import LanceRepo
from cogvault.storage.sqlite_repo import VaultRepo


@pytest.fixture(scope="session")
def perf_vault_db(tmp_path_factory):
    if not os.environ.get("COGVAULT_PERF"):
        pytest.skip("set COGVAULT_PERF=1 to run perf tests")
    base = tmp_path_factory.mktemp("perf_vault")
    db = base / "db.sqlite"
    lance = base / "lance"
    repo = VaultRepo(db)
    repo.init()
    lrepo = LanceRepo(lance)
    lrepo.init(dim=4)
    # 200 sources x 50 chunks each = 10,000 chunks
    rng = np.random.default_rng(42)
    rows_batch = []
    for s in range(200):
        sid = repo.upsert_source(f"/src/{s}.md", f"hash{s}", 1000, "md")
        for seq in range(50):
            text = f"chunk {s}-{seq} discusses topic {seq % 20}"
            cid = repo.insert_chunk(sid, seq, text, len(text.split()))
            rows_batch.append(
                {
                    "chunk_id": cid,
                    "source_id": sid,
                    "vector": rng.standard_normal(4).astype("float32"),
                }
            )
            if len(rows_batch) >= 500:
                lrepo.upsert(rows_batch)
                rows_batch = []
    if rows_batch:
        lrepo.upsert(rows_batch)
    return {"db": db, "lance": lance, "vault_root": base}
