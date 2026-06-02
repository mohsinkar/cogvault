from pathlib import Path

import numpy as np

from cogvault.storage.lance_repo import LanceRepo
from cogvault.storage.sqlite_repo import VaultRepo


def vector_search(
    vault_db_path: Path, lance_path: Path, query_vec: np.ndarray, k: int = 12
) -> list[dict]:
    lance = LanceRepo(lance_path)
    lance.init(dim=query_vec.shape[0])
    raw = lance.search(query_vec, k=k)
    if not raw:
        return []
    repo = VaultRepo(vault_db_path)
    repo.init()
    chunks_by_id = {}
    for r in raw:
        cid = int(r["chunk_id"])
        if cid in chunks_by_id:
            continue
        chunks_by_id[cid] = None  # placeholder
    # fetch chunk text in one pass
    placeholders = ",".join("?" * len(chunks_by_id))
    import sqlite3

    conn = sqlite3.connect(vault_db_path)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            f"SELECT id, source_id, text FROM chunks WHERE id IN ({placeholders}) AND valid_to IS NULL",
            list(chunks_by_id.keys()),
        ).fetchall()
        text_map = {r["id"]: dict(r) for r in rows}
    finally:
        conn.close()
    out = []
    for r in raw:
        cid = int(r["chunk_id"])
        if cid not in text_map:
            continue
        # lancedb returns _distance; lower is better. Convert to a similarity score.
        dist = r.get("_distance", 0.0)
        score = float(1.0 / (1.0 + dist))
        out.append(
            {
                "chunk_id": cid,
                "source_id": int(r["source_id"]),
                "text": text_map[cid]["text"],
                "score": score,
            }
        )
    return out
