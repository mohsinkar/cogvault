from pathlib import Path

from cogvault.storage.sqlite_repo import VaultRepo


def fts_search(vault_db_path: Path, query: str, k: int = 12) -> list[dict]:
    repo = VaultRepo(vault_db_path)
    repo.init()
    hits = repo.fts_search(query, limit=k)
    out = []
    for rank, h in enumerate(hits):
        # bm25 isn't returned directly; synthesise a rank-based score
        out.append(
            {
                "chunk_id": h["id"],
                "source_id": h["source_id"],
                "text": h["text"],
                "score": 1.0 / (1.0 + rank),
            }
        )
    return out
