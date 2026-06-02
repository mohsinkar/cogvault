"""Unit tests for cogvault.dashboard.data."""

from __future__ import annotations

import json
import sqlite3

from cogvault.dashboard import data
from cogvault.jobs.model import Job
from cogvault.jobs.progress import ProgressWriter
from cogvault.paths import vault_dir
from cogvault.storage.registry import Registry
from cogvault.storage.sqlite_schema import init_db
from cogvault.version import SCHEMA_VERSION, __version__


def _seed_vault(name: str, archetype: str = "general"):
    reg = Registry.load()
    reg.add_vault(name, archetype=archetype)
    vd = vault_dir(name)
    db = vd / ".cogvault" / "db.sqlite"
    init_db(db)
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "INSERT INTO sources(path, content_hash, archetype, ingested_at, bytes, format) "
            "VALUES ('/x.md', 'hash123', ?, '2026-05-26T10:00:00+00:00', 100, 'md')",
            (archetype,),
        )
        sid = conn.execute("SELECT id FROM sources WHERE path='/x.md'").fetchone()[0]
        conn.execute(
            "INSERT INTO chunks(source_id, seq, text, token_count) VALUES (?,0,'hello',1)",
            (sid,),
        )
        conn.execute(
            "INSERT INTO chunks(source_id, seq, text, token_count) VALUES (?,1,'world',1)",
            (sid,),
        )
        conn.execute(
            "INSERT INTO entities(kind, canonical, first_seen) "
            "VALUES ('person', 'Alice', '2026-05-26T10:00:00+00:00')"
        )
        conn.execute(
            "INSERT INTO entities(kind, canonical, first_seen) "
            "VALUES ('person', 'Bob',   '2026-05-26T10:00:00+00:00')"
        )
        conn.execute(
            "INSERT INTO edges(src_entity_id, dst_entity_id, kind, valid_from) "
            "VALUES (1, 2, 'knows', '2026-05-26T10:00:00+00:00')"
        )
        conn.commit()
    finally:
        conn.close()
    # graph.json snapshot
    gjson = vd / ".cogvault" / "graph.json"
    gjson.write_text(
        json.dumps(
            {
                "nodes": [{"id": 1}, {"id": 2}],
                "edges": [{"src": 1, "dst": 2}],
                "stats": {"node_count": 2, "edge_count": 1},
            }
        ),
        encoding="utf-8",
    )


def test_get_version():
    v = data.get_version()
    assert v["version"] == __version__
    assert v["schema"] == SCHEMA_VERSION
    assert "brain_home" in v


def test_get_vaults_empty():
    assert data.get_vaults() == []


def test_get_vaults_with_seeded_vault(isolated_brain_home):
    _seed_vault("notes", archetype="people")
    out = data.get_vaults()
    assert len(out) == 1
    v = out[0]
    assert v["name"] == "notes"
    assert v["archetype"] == "people"
    assert v["chunk_count"] == 2
    assert v["entity_count"] == 2
    assert v["edge_count"] == 1
    assert v["source_count"] == 1
    assert v["last_ingest_at"] == "2026-05-26T10:00:00+00:00"
    assert v["graph_node_count"] == 2
    assert v["graph_edge_count"] == 1


def test_get_vaults_handles_missing_db(isolated_brain_home):
    # Registered but no .cogvault/db.sqlite yet.
    reg = Registry.load()
    reg.add_vault("ghost")
    out = data.get_vaults()
    assert len(out) == 1
    assert out[0]["chunk_count"] == 0
    assert out[0]["last_ingest_at"] is None


def test_get_jobs_empty(isolated_brain_home):
    assert data.get_jobs() == []


def test_get_jobs_with_progress(isolated_brain_home):
    j = Job.create(kind="ingest", spec={"vault": "notes", "path": "/data"})
    j.set_state("running")
    pw = ProgressWriter(j)
    pw.emit(stage="parse", done=2, total=10)
    pw.emit(stage="chunk", done=5, total=10)

    rows = data.get_jobs()
    assert len(rows) == 1
    row = rows[0]
    assert row["id"] == j.id
    assert row["kind"] == "ingest"
    assert row["state"] == "running"
    assert row["spec"]["vault"] == "notes"
    last = row["last_progress_event"]
    assert last is not None
    assert last["stage"] == "chunk"
    assert last["done"] == 5
    assert last["total"] == 10


def test_get_job_returns_event_tail(isolated_brain_home):
    j = Job.create(kind="extract", spec={})
    pw = ProgressWriter(j)
    for i in range(5):
        pw.emit(stage="step", i=i)

    full = data.get_job(j.id, tail_n=3)
    assert full is not None
    assert full["id"] == j.id
    assert len(full["events"]) == 3
    assert full["events"][-1]["i"] == 4


def test_get_job_missing(isolated_brain_home):
    assert data.get_job("does-not-exist") is None


def test_get_doctor_returns_list(isolated_brain_home):
    results = data.get_doctor()
    assert isinstance(results, list)
    assert len(results) > 0
    for r in results:
        assert set(r.keys()) >= {"name", "status", "detail", "fix_hint"}
        assert r["status"] in ("ok", "warn", "fail")
