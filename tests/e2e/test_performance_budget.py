"""M6.3 performance budget assertions (gated by COGVAULT_PERF=1).

Spec Section 13 budgets covered here:

- ``doctor`` full check: < 2s
- FTS search alone on 10k chunks: < 200ms
- ``init`` cold (no fastembed download): < 500ms
- graph build at 1k entities: < 500ms

The cold-hybrid budget at 10k chunks lives in ``test_query_perf.py``.
"""

from __future__ import annotations

import os
import time

import pytest
from typer.testing import CliRunner

runner = CliRunner()


@pytest.mark.skipif(not os.environ.get("COGVAULT_PERF"), reason="perf gated")
def test_doctor_under_2s(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("CLAUDE_HOME", str(tmp_path / "claude"))
    from cogvault.__main__ import app

    runner.invoke(app, ["init"])
    t0 = time.perf_counter()
    runner.invoke(app, ["doctor"])
    elapsed = (time.perf_counter() - t0) * 1000
    assert elapsed < 2000, f"doctor took {elapsed:.0f}ms"


@pytest.mark.skipif(not os.environ.get("COGVAULT_PERF"), reason="perf gated")
def test_fts_search_under_200ms_at_10k(perf_vault_db):
    from cogvault.retrieval.fts import fts_search

    db = perf_vault_db["db"]
    # Warm SQLite page cache, then measure.
    _ = fts_search(db, "topic", k=12)
    t0 = time.perf_counter()
    _ = fts_search(db, "topic", k=12)
    elapsed = (time.perf_counter() - t0) * 1000
    assert elapsed < 200, f"FTS took {elapsed:.0f}ms"


@pytest.mark.skipif(not os.environ.get("COGVAULT_PERF"), reason="perf gated")
def test_init_under_500ms(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path / "h"))
    monkeypatch.setenv("CLAUDE_HOME", str(tmp_path / "c"))
    from cogvault.__main__ import app

    t0 = time.perf_counter()
    # --no-claude-files skips the artifact write so we measure the brain
    # bootstrap proper, not 44 markdown file copies.
    runner.invoke(app, ["init", "--no-claude-files"])
    elapsed = (time.perf_counter() - t0) * 1000
    assert elapsed < 500, f"init took {elapsed:.0f}ms"


@pytest.mark.skipif(not os.environ.get("COGVAULT_PERF"), reason="perf gated")
def test_graph_build_1k_entities_under_500ms(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("CLAUDE_HOME", str(tmp_path / "claude"))
    from cogvault.__main__ import app
    from cogvault.graph.builder import build_graph
    from cogvault.paths import vault_dir
    from cogvault.storage.sqlite_repo import VaultRepo

    runner.invoke(app, ["init", "--no-claude-files"])
    # Use the underlying repo directly to skip the vault-create embedder
    # bootstrap (which downloads fastembed weights).
    from cogvault.storage.registry import Registry

    Registry.load().add_vault("perf-graph", "general")
    vd = vault_dir("perf-graph")
    (vd / ".cogvault").mkdir(parents=True, exist_ok=True)
    repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
    repo.init()
    ids = [repo.upsert_entity("person", f"Person {i}") for i in range(1000)]
    # 500 edges so the snapshot has both nodes and edges.
    for i in range(500):
        repo.insert_edge(ids[i], ids[i + 1], "co-occurs")
    t0 = time.perf_counter()
    snap = build_graph("perf-graph")
    elapsed = (time.perf_counter() - t0) * 1000
    assert snap["stats"]["node_count"] == 1000
    assert elapsed < 500, f"graph build took {elapsed:.0f}ms"
