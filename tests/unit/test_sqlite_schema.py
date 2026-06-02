import sqlite3

from cogvault.storage.sqlite_schema import current_version, init_db


def test_init_creates_all_tables(tmp_path):
    db = tmp_path / "x.db"
    init_db(db)
    conn = sqlite3.connect(db)
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for t in (
        "sources",
        "chunks",
        "entities",
        "edges",
        "schema_version",
        "chunks_fts",
        "jobs_meta",
    ):
        assert t in tables, f"missing {t}"


def test_version_starts_at_1(tmp_path):
    db = tmp_path / "x.db"
    init_db(db)
    assert current_version(db) == 1
