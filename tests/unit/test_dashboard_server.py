"""Integration tests for the dashboard HTTP server."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request

import pytest

from cogvault.dashboard.server import make_server


@pytest.fixture
def running_server(isolated_brain_home):
    server = make_server("127.0.0.1", 0)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()
        t.join(timeout=2.0)


def _get(url: str, timeout: float = 3.0):
    return urllib.request.urlopen(url, timeout=timeout)


def _get_json(url: str):
    with _get(url) as r:
        assert r.status == 200
        return json.loads(r.read().decode("utf-8"))


def test_root_serves_html(running_server):
    with _get(f"{running_server}/") as r:
        assert r.status == 200
        ct = r.headers.get("Content-Type", "")
        assert "text/html" in ct
        body = r.read().decode("utf-8")
        assert "cogvault dashboard" in body
        assert "/dashboard.css" in body
        assert "/dashboard.js" in body


def test_static_css_and_js(running_server):
    with _get(f"{running_server}/dashboard.css") as r:
        assert r.status == 200
        assert "text/css" in r.headers.get("Content-Type", "")
    with _get(f"{running_server}/dashboard.js") as r:
        assert r.status == 200
        ct = r.headers.get("Content-Type", "")
        assert "javascript" in ct or "text" in ct


def test_api_version(running_server):
    v = _get_json(f"{running_server}/api/version")
    assert "version" in v
    assert "schema" in v
    assert "brain_home" in v


def test_api_vaults_empty(running_server):
    vaults = _get_json(f"{running_server}/api/vaults")
    assert vaults == []


def test_api_jobs_empty(running_server):
    jobs = _get_json(f"{running_server}/api/jobs")
    assert jobs == []


def test_api_doctor(running_server):
    checks = _get_json(f"{running_server}/api/doctor")
    assert isinstance(checks, list)
    assert len(checks) > 0
    assert {"name", "status", "detail", "fix_hint"} <= set(checks[0].keys())


def test_api_job_not_found(running_server):
    with pytest.raises(urllib.error.HTTPError) as ei:
        _get(f"{running_server}/api/jobs/nope-not-here")
    assert ei.value.code == 404


def test_api_unknown_endpoint_404(running_server):
    with pytest.raises(urllib.error.HTTPError) as ei:
        _get(f"{running_server}/api/wat")
    assert ei.value.code == 404


def test_static_path_traversal_blocked(running_server):
    # Encoded ".." should not escape the static dir.
    with pytest.raises(urllib.error.HTTPError) as ei:
        _get(f"{running_server}/../pyproject.toml")
    assert ei.value.code == 404


# ---- v0.2.1 tier-2 / tier-3 routes ----------------------------------------


def _seed_minimal_vault(name: str = "v"):
    """Register a vault and create a near-empty SQLite DB inside it."""
    import sqlite3

    from cogvault.paths import vault_dir
    from cogvault.storage.registry import Registry
    from cogvault.storage.sqlite_schema import init_db

    Registry.load().add_vault(name)
    db = vault_dir(name) / ".cogvault" / "db.sqlite"
    init_db(db)
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "INSERT INTO entities(kind, canonical, first_seen) "
            "VALUES ('person', 'Alice', '2026-05-26T10:00:00+00:00')"
        )
        conn.commit()
    finally:
        conn.close()


def test_api_vault_entities_404_for_unknown(running_server):
    with pytest.raises(urllib.error.HTTPError) as ei:
        _get(f"{running_server}/api/vaults/nope/entities")
    assert ei.value.code == 404


def test_api_vault_entities_ok(running_server):
    _seed_minimal_vault("v")
    out = _get_json(f"{running_server}/api/vaults/v/entities")
    assert out["vault"] == "v"
    assert out["total"] == 1
    assert out["entities"][0]["canonical"] == "Alice"


def test_api_vault_entities_with_filters(running_server):
    _seed_minimal_vault("v")
    out = _get_json(f"{running_server}/api/vaults/v/entities?kind=person&search=ali")
    assert out["total"] == 1


def test_api_vault_entity_evidence(running_server):
    _seed_minimal_vault("v")
    out = _get_json(f"{running_server}/api/vaults/v/entities/1")
    assert out["entity"]["canonical"] == "Alice"
    assert out["edges"] == []


def test_api_vault_entity_evidence_bad_id(running_server):
    _seed_minimal_vault("v")
    with pytest.raises(urllib.error.HTTPError) as ei:
        _get(f"{running_server}/api/vaults/v/entities/not-a-number")
    assert ei.value.code == 400


def test_api_vault_graph_empty(running_server):
    _seed_minimal_vault("v")
    out = _get_json(f"{running_server}/api/vaults/v/graph")
    assert out["vault"] == "v"
    assert out["nodes"] == []
    assert out["edges"] == []


def test_api_vault_query_fts(running_server):
    import sqlite3

    from cogvault.paths import vault_dir

    _seed_minimal_vault("v")
    db = vault_dir("v") / ".cogvault" / "db.sqlite"
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "INSERT INTO sources(path, content_hash, archetype, ingested_at, bytes, format) "
            "VALUES ('/x.md', 'h', 'general', '2026-05-26T10:00:00+00:00', 100, 'md')"
        )
        sid = conn.execute("SELECT id FROM sources").fetchone()[0]
        conn.execute(
            "INSERT INTO chunks(source_id, seq, text, token_count) VALUES (?,0,'security review notes',3)",
            (sid,),
        )
        conn.commit()
    finally:
        conn.close()
    out = _get_json(f"{running_server}/api/vaults/v/query?q=security&mode=fts&k=5")
    assert out["mode"] == "fts"
    assert out["results"]


def test_api_invalid_vault_name_rejected(running_server):
    # Path-traversal-y names should not be accepted.
    with pytest.raises(urllib.error.HTTPError) as ei:
        _get(f"{running_server}/api/vaults/..%2Fevil/entities")
    # parse_qs decoded; depending on URL parser this may surface as 400 or 404.
    assert ei.value.code in (400, 404)
