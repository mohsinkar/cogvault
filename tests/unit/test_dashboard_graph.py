"""Unit tests for the dashboard's graph snapshot endpoint."""

from __future__ import annotations

import json

import pytest

from cogvault.dashboard import data
from cogvault.paths import vault_dir
from cogvault.storage.registry import Registry


def test_get_vault_graph_unknown_vault(isolated_brain_home):
    with pytest.raises(data.VaultNotFoundError):
        data.get_vault_graph("nope")


def test_get_vault_graph_missing_file_returns_empty(isolated_brain_home):
    Registry.load().add_vault("v")
    out = data.get_vault_graph("v")
    assert out["vault"] == "v"
    assert out["nodes"] == []
    assert out["edges"] == []
    assert out["stats"] == {"node_count": 0, "edge_count": 0}


def test_get_vault_graph_returns_snapshot(isolated_brain_home):
    Registry.load().add_vault("v")
    vd = vault_dir("v")
    (vd / ".cogvault").mkdir(parents=True, exist_ok=True)
    snapshot = {
        "vault": "v",
        "nodes": [
            {"id": 1, "kind": "person", "canonical": "Alice"},
            {"id": 2, "kind": "org", "canonical": "Acme"},
        ],
        "edges": [{"src": 1, "dst": 2, "kind": "works_at"}],
        "stats": {"node_count": 2, "edge_count": 1},
    }
    (vd / ".cogvault" / "graph.json").write_text(json.dumps(snapshot), encoding="utf-8")
    out = data.get_vault_graph("v")
    assert out["vault"] == "v"
    assert len(out["nodes"]) == 2
    assert len(out["edges"]) == 1
    assert out["stats"]["node_count"] == 2
    assert out["stats"]["edge_count"] == 1


def test_get_vault_graph_backfills_stats(isolated_brain_home):
    """If graph.json is missing stats, we should compute them from nodes/edges."""
    Registry.load().add_vault("v")
    vd = vault_dir("v")
    (vd / ".cogvault").mkdir(parents=True, exist_ok=True)
    snapshot = {
        "nodes": [{"id": 1}, {"id": 2}, {"id": 3}],
        "edges": [{"src": 1, "dst": 2}],
    }
    (vd / ".cogvault" / "graph.json").write_text(json.dumps(snapshot), encoding="utf-8")
    out = data.get_vault_graph("v")
    assert out["stats"]["node_count"] == 3
    assert out["stats"]["edge_count"] == 1


def test_get_vault_graph_handles_malformed_json(isolated_brain_home):
    Registry.load().add_vault("v")
    vd = vault_dir("v")
    (vd / ".cogvault").mkdir(parents=True, exist_ok=True)
    (vd / ".cogvault" / "graph.json").write_text("{not json", encoding="utf-8")
    out = data.get_vault_graph("v")
    assert out["nodes"] == []
    assert out["edges"] == []
