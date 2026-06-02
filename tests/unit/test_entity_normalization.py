"""Normalization at the RunnerResult -> SQLite boundary (v0.1.3 #5j).

The ScriptRunner returns ``canonical`` + a narrow kind vocabulary, while the
LLM runners (claude-cli, codex-cli) return ``canonical_name`` + the full
``entity_set_v1`` enum (``organization``, ``project``, ...). Pre-v0.1.3 the
persistence layer in ``cli/entities.py`` only read the script shape, so
claude-cli output was silently dropped. These tests pin the normalization
boundary so both shapes persist.
"""

from __future__ import annotations

from cogvault.cli.entities import _normalize_edge, _normalize_entity

# ---------------------------------------------------------------------------
# _normalize_entity
# ---------------------------------------------------------------------------


def test_normalize_script_shape():
    e = _normalize_entity({"kind": "person", "canonical": "Jane Doe", "aliases": []})
    assert e is not None
    assert e["canonical"] == "Jane Doe"
    assert e["kind"] == "person"


def test_normalize_claude_shape():
    e = _normalize_entity(
        {
            "kind": "organization",
            "canonical_name": "ACME Corp",
            "chunk_indices": [0],
            "confidence": 0.95,
            "attributes": {"founded": 1999},
        }
    )
    assert e is not None
    assert e["canonical"] == "ACME Corp"
    assert e["kind"] == "org"  # mapped from organization
    assert e["confidence"] == 0.95
    assert e["attributes"]["founded"] == 1999
    assert e["chunk_indices"] == [0]


def test_normalize_project_kind_passes_through():
    e = _normalize_entity({"kind": "project", "canonical_name": "Apollo"})
    assert e is not None
    assert e["kind"] == "project"
    assert e["canonical"] == "Apollo"


def test_normalize_technology_and_system_pass_through():
    # The entity_set_v1 enum allows technology + system as first-class
    # kinds. Don't fold them into 'concept'.
    t = _normalize_entity({"kind": "technology", "canonical_name": "React"})
    s = _normalize_entity({"kind": "system", "canonical_name": "Claims Portal"})
    assert t is not None and t["kind"] == "technology"
    assert s is not None and s["kind"] == "system"


def test_normalize_rejects_missing_canonical():
    assert _normalize_entity({"kind": "person"}) is None
    assert _normalize_entity({"kind": "person", "canonical": ""}) is None
    # 'x' is too short (< 2 chars)
    assert _normalize_entity({"kind": "person", "canonical_name": "x"}) is None


def test_normalize_rejects_non_dict():
    assert _normalize_entity(None) is None  # type: ignore[arg-type]
    assert _normalize_entity("oops") is None  # type: ignore[arg-type]


def test_normalize_empty_kind_defaults_to_concept():
    e = _normalize_entity({"canonical_name": "SomeThing"})
    assert e is not None
    assert e["kind"] == "concept"


def test_normalize_strips_whitespace():
    e = _normalize_entity({"kind": "person", "canonical_name": "  Jane Doe  "})
    assert e is not None
    assert e["canonical"] == "Jane Doe"


# ---------------------------------------------------------------------------
# _normalize_edge
# ---------------------------------------------------------------------------


def test_normalize_edge_script_shape():
    ents = [
        {"id": 1, "kind": "person", "canonical": "A"},
        {"id": 2, "kind": "person", "canonical": "B"},
    ]
    ed = _normalize_edge({"src_id": 1, "dst_id": 2, "kind": "co-occurs"}, ents)
    assert ed == {"src_id": 1, "dst_id": 2, "kind": "co-occurs"}


def test_normalize_edge_claude_shape_resolves_pair_idx():
    # i<j enumeration over 3 entities yields pairs:
    #   pair 0 = (id=1, id=2)
    #   pair 1 = (id=1, id=3)
    #   pair 2 = (id=2, id=3)
    ents = [
        {"id": 1, "kind": "person", "canonical": "A"},
        {"id": 2, "kind": "org", "canonical": "B"},
        {"id": 3, "kind": "project", "canonical": "C"},
    ]
    ed = _normalize_edge({"pair_idx": 1, "edge_type": "works_on", "confidence": 0.9}, ents)
    assert ed == {"src_id": 1, "dst_id": 3, "kind": "works_on"}


def test_normalize_edge_rejects_out_of_range_pair_idx():
    ents = [
        {"id": 1, "kind": "person", "canonical": "A"},
        {"id": 2, "kind": "person", "canonical": "B"},
    ]
    assert _normalize_edge({"pair_idx": 99, "edge_type": "x"}, ents) is None
    assert _normalize_edge({"pair_idx": -1, "edge_type": "x"}, ents) is None


def test_normalize_edge_rejects_missing_kind():
    ents = [
        {"id": 1, "kind": "person", "canonical": "A"},
        {"id": 2, "kind": "person", "canonical": "B"},
    ]
    assert _normalize_edge({"src_id": 1, "dst_id": 2}, ents) is None
    assert _normalize_edge({"src_id": 1, "dst_id": 2, "kind": ""}, ents) is None


def test_normalize_edge_rejects_non_dict():
    assert _normalize_edge(None, []) is None  # type: ignore[arg-type]
