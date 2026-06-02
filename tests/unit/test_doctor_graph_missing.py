"""v0.3.0 #5p: doctor must surface the 'graph.json never written' case.

When entity extraction succeeds but build_graph is skipped (e.g. the structure
chain caught a structure_error), the vault SQLite has entities + edges but
graph.json was never written. The pre-existing check_graph_freshness only
compared counts when graph.json EXISTED, so this state was silent and users
discovered it via an empty GRAPH tab. This asserts the missing-snapshot case
is now flagged as a warning.
"""

from __future__ import annotations

import numpy as np
import pytest
from typer.testing import CliRunner

from cogvault.__main__ import app
from cogvault.doctor.checks import check_graph_freshness

runner = CliRunner()


class _StubEmbedder:
    def __init__(self, *a, **kw):
        self.dim = 4
        self.batch_size = 32

    def embed(self, texts):
        return [np.zeros(4, dtype="float32") for _ in texts]


@pytest.fixture
def patched_claude_home(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_HOME", str(tmp_path / "claude"))
    return tmp_path / "claude"


@pytest.fixture
def patched_embedder(monkeypatch):
    monkeypatch.setattr("cogvault.cli.vault.Embedder", _StubEmbedder)
    monkeypatch.setattr("cogvault.ingest.pipeline.Embedder", _StubEmbedder)


def test_graph_freshness_warns_when_snapshot_missing_but_entities_exist(
    patched_claude_home, patched_embedder
):
    from cogvault.paths import vault_dir
    from cogvault.storage.sqlite_repo import VaultRepo

    runner.invoke(app, ["init", "--no-claude-files"])
    runner.invoke(app, ["vault", "create", "v1"])

    # Seed entities but DON'T build graph.json -> the #5p signature.
    vd = vault_dir("v1")
    repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
    repo.init()
    repo.upsert_entity("person", "Jane Doe", [])
    repo.upsert_entity("org", "ACME", [])

    gj = vd / ".cogvault" / "graph.json"
    assert not gj.exists()

    res = check_graph_freshness()
    assert res.status == "warn", res
    assert "v1" in res.detail
    assert res.fix_hint
