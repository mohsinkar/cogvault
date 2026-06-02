"""SQLite connection lifecycle: every VaultRepo call must close its handle.

v0.1.2 #7. Pre-fix the `with self._conn() as c:` block used sqlite3's bare
context manager which commits but never closes, leaking one connection per
method call. This compounded in long-running ingest jobs and made
``tmp_path`` cleanup flaky on Windows.

The fix is a true ``@contextmanager`` wrapper that closes in a ``finally``.
We assert no net growth in tracked ``sqlite3.Connection`` instances after a
burst of repo operations.
"""

from __future__ import annotations

import gc
import sqlite3

from cogvault.storage.sqlite_repo import VaultRepo


def _count_live_connections() -> int:
    gc.collect()
    return sum(1 for o in gc.get_objects() if isinstance(o, sqlite3.Connection))


def test_no_connection_leak_under_load(tmp_path):
    repo = VaultRepo(tmp_path / "v.db")
    repo.init()
    sid = repo.upsert_source("/x/a.md", "h", 10, "md")
    repo.insert_chunk(sid, 0, "warmup chunk", 2)

    baseline = _count_live_connections()

    # Mix of read + write methods exercising _conn().
    for i in range(500):
        repo.upsert_source(f"/x/{i}.md", f"h-{i}", 10 + i, "md")
        repo.list_chunks(limit=1)
        repo.count_chunks()
        repo.fts_search("warmup", limit=1)

    after = _count_live_connections()
    # Allow tiny slack for cycles still pending finalization, but the leak
    # we are guarding against grows linearly with calls (would be ~500+).
    assert after - baseline <= 5, f"sqlite3.Connection leak: baseline={baseline} after={after}"


def test_context_manager_rolls_back_on_exception(tmp_path):
    """If a caller raises inside the with-block, the partial txn must
    rollback. Verifies the contextmanager wraps yield in try/except."""
    repo = VaultRepo(tmp_path / "v.db")
    repo.init()
    sid = repo.upsert_source("/x/a.md", "h", 10, "md")

    try:
        with repo._conn() as c:
            c.execute(
                "INSERT INTO chunks(source_id,seq,text,token_count) VALUES (?,?,?,?)",
                (sid, 0, "transient", 1),
            )
            raise RuntimeError("boom")
    except RuntimeError:
        pass

    # The inserted chunk should NOT survive -- proves rollback fired.
    rows = repo.list_chunks_for_source(sid)
    assert rows == []
