import sqlite3
from pathlib import Path

from cogvault.version import SCHEMA_VERSION

DDL_V1 = [
    "PRAGMA journal_mode=WAL;",
    """CREATE TABLE IF NOT EXISTS schema_version (
        version INTEGER PRIMARY KEY,
        applied_at TEXT NOT NULL
    );""",
    """CREATE TABLE IF NOT EXISTS sources (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        path TEXT NOT NULL UNIQUE,
        content_hash TEXT NOT NULL,
        archetype TEXT,
        ingested_at TEXT NOT NULL,
        valid_to TEXT,
        bytes INTEGER,
        format TEXT
    );""",
    "CREATE INDEX IF NOT EXISTS idx_sources_hash ON sources(content_hash);",
    """CREATE TABLE IF NOT EXISTS chunks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source_id INTEGER NOT NULL,
        seq INTEGER NOT NULL,
        text TEXT NOT NULL,
        token_count INTEGER,
        section_path TEXT,
        line_start INTEGER,
        line_end INTEGER,
        embedded_at TEXT,
        valid_to TEXT,
        FOREIGN KEY(source_id) REFERENCES sources(id)
    );""",
    "CREATE INDEX IF NOT EXISTS idx_chunks_source ON chunks(source_id);",
    """CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
        text,
        content='chunks',
        content_rowid='id',
        tokenize='porter unicode61'
    );""",
    """CREATE TRIGGER IF NOT EXISTS chunks_ai AFTER INSERT ON chunks BEGIN
        INSERT INTO chunks_fts(rowid, text) VALUES (new.id, new.text);
    END;""",
    """CREATE TRIGGER IF NOT EXISTS chunks_ad AFTER DELETE ON chunks BEGIN
        INSERT INTO chunks_fts(chunks_fts, rowid, text) VALUES('delete', old.id, old.text);
    END;""",
    """CREATE TABLE IF NOT EXISTS entities (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        kind TEXT NOT NULL,
        canonical TEXT NOT NULL,
        aliases TEXT,
        first_seen TEXT NOT NULL,
        valid_to TEXT,
        UNIQUE(kind, canonical)
    );""",
    """CREATE TABLE IF NOT EXISTS edges (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        src_entity_id INTEGER NOT NULL,
        dst_entity_id INTEGER NOT NULL,
        kind TEXT NOT NULL,
        evidence_chunk_id INTEGER,
        valid_from TEXT NOT NULL,
        valid_to TEXT,
        FOREIGN KEY(src_entity_id) REFERENCES entities(id),
        FOREIGN KEY(dst_entity_id) REFERENCES entities(id)
    );""",
    """CREATE TABLE IF NOT EXISTS jobs_meta (
        job_id TEXT PRIMARY KEY,
        spec TEXT NOT NULL,
        created_at TEXT NOT NULL
    );""",
]


def init_db(path: Path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        for stmt in DDL_V1:
            conn.execute(stmt)
        conn.execute(
            "INSERT OR IGNORE INTO schema_version(version, applied_at) VALUES (?, datetime('now'))",
            (SCHEMA_VERSION,),
        )
        conn.commit()
    finally:
        conn.close()


def current_version(path: Path) -> int:
    conn = sqlite3.connect(path)
    try:
        row = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()
        return row[0] or 0
    finally:
        conn.close()
