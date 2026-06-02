"""LanceDB vector store repository for chunk embeddings."""

from __future__ import annotations

from pathlib import Path

import lancedb
import numpy as np
import pyarrow as pa


class LanceRepo:
    """Thin wrapper around a LanceDB ``chunks`` table.

    Stores per-chunk fixed-size float32 vectors keyed by ``chunk_id`` with a
    ``source_id`` foreign key for filtering/deletion.
    """

    def __init__(self, path: Path):
        self.path = Path(path)
        self._db = None
        self._table = None

    def init(self, dim: int) -> None:
        """Open (or create) the LanceDB database at ``self.path``.

        Creates the ``chunks`` table with a fixed-size-list vector column of
        the given dimension if it does not already exist.
        """
        self.path.mkdir(parents=True, exist_ok=True)
        self._db = lancedb.connect(self.path)
        # Newer lancedb returns a ListTablesResponse object whose `in` check
        # iterates field names, not table names; pull `.tables` if present.
        tables_resp = self._db.list_tables()
        existing = tables_resp.tables if hasattr(tables_resp, "tables") else list(tables_resp)
        if "chunks" not in existing:
            schema = pa.schema(
                [
                    pa.field("chunk_id", pa.int64()),
                    pa.field("source_id", pa.int64()),
                    pa.field("vector", pa.list_(pa.float32(), dim)),
                ]
            )
            self._table = self._db.create_table("chunks", schema=schema)
        else:
            self._table = self._db.open_table("chunks")

    def _open(self):
        if self._table is None:
            self._db = lancedb.connect(self.path)
            self._table = self._db.open_table("chunks")
        return self._table

    def upsert(self, rows: list[dict]) -> None:
        """Upsert rows keyed by ``chunk_id``.

        Pre-fix this only called ``t.add(...)``; re-inserting the same
        ``chunk_id`` silently created duplicate rows, which broke reingest
        of changed sources and ``reindex --scope vectors`` re-embed. We now
        delete any matching ``chunk_id`` rows first, then add. Lance has no
        true single-statement upsert at this version, so we accept the
        ``delete`` then ``add`` two-step. See v0.1.2 #8.

        Each row must include ``chunk_id``, ``source_id``, ``vector``.
        """
        if not rows:
            return
        t = self._open()
        ids = [int(r["chunk_id"]) for r in rows]
        if ids:
            t.delete(f"chunk_id IN ({','.join(map(str, ids))})")
        t.add([{**r, "vector": r["vector"].tolist()} for r in rows])

    def search(self, vec: np.ndarray, k: int = 12) -> list[dict]:
        """Return the top-k nearest rows as dicts (sorted by distance ascending).

        Uses ``to_arrow().to_pylist()`` instead of ``to_pandas()`` so the
        ``[ingest]`` extras don't have to drag pandas in for one method.
        """
        t = self._open()
        return t.search(vec.tolist()).limit(k).to_arrow().to_pylist()

    def count(self) -> int:
        """Return the number of rows in the chunks table."""
        t = self._open()
        return t.count_rows()

    def delete_by_chunk_ids(self, ids: list[int]) -> None:
        """Delete rows whose ``chunk_id`` is in ``ids``."""
        if not ids:
            return
        t = self._open()
        t.delete(f"chunk_id IN ({','.join(map(str, ids))})")
