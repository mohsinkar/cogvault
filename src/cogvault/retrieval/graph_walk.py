from pathlib import Path

from cogvault.storage.sqlite_repo import VaultRepo


def graph_walk(
    vault_db_path: Path, seed_entity_ids: list[int], hops: int = 1, k: int = 12
) -> list[dict]:
    repo = VaultRepo(vault_db_path)
    repo.init()
    edges = repo.list_edges()
    # 1-hop neighbours + the seeds themselves
    relevant = set(seed_entity_ids)
    if hops >= 1:
        for e in edges:
            if e["src_entity_id"] in seed_entity_ids:
                relevant.add(e["dst_entity_id"])
            if e["dst_entity_id"] in seed_entity_ids:
                relevant.add(e["src_entity_id"])
    # collect evidence chunk ids from edges touching relevant entities
    chunk_ids = []
    for e in edges:
        if e["src_entity_id"] in relevant or e["dst_entity_id"] in relevant:
            if e["evidence_chunk_id"]:
                chunk_ids.append(e["evidence_chunk_id"])
    # dedup preserving order
    seen = set()
    ordered = []
    for cid in chunk_ids:
        if cid in seen:
            continue
        seen.add(cid)
        ordered.append(cid)
    if not ordered:
        return []
    import sqlite3

    conn = sqlite3.connect(vault_db_path)
    conn.row_factory = sqlite3.Row
    try:
        placeholders = ",".join("?" * len(ordered))
        rows = {
            r["id"]: dict(r)
            for r in conn.execute(
                f"SELECT id, source_id, text FROM chunks WHERE id IN ({placeholders}) AND valid_to IS NULL",
                ordered,
            )
        }
    finally:
        conn.close()
    out = []
    for rank, cid in enumerate(ordered[:k]):
        if cid not in rows:
            continue
        out.append(
            {
                "chunk_id": cid,
                "source_id": rows[cid]["source_id"],
                "text": rows[cid]["text"],
                "score": 1.0 / (1.0 + rank),
            }
        )
    return out


def seed_entity_ids_from_text(vault_db_path: Path, text: str) -> list[int]:
    """Look up entities whose canonical appears in the query text."""
    repo = VaultRepo(vault_db_path)
    repo.init()
    ents = repo.list_entities()
    text_lower = text.lower()
    return [e["id"] for e in ents if e["canonical"].lower() in text_lower]
