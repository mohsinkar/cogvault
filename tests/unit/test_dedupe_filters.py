"""Tests for the v0.1.5 dedupe --auto safety filter (#5m).

These exercise :func:`cogvault.cli.dedupe._filter_proposals` directly --
the function the CLI calls before applying merges. Keeping the unit
tests at the function level (rather than only at the CLI level) makes
it cheap to add new skip reasons later (e.g. ``cross_kind_when_strict``
or ``alias_only_diff``) without standing up a vault each time.
"""

from cogvault.cli.dedupe import _SEQUENTIAL_RE, _filter_proposals


def test_sequential_re_matches_common_patterns():
    assert _SEQUENTIAL_RE.match("SOW-001")
    assert _SEQUENTIAL_RE.match("PROJ_42")
    assert _SEQUENTIAL_RE.match("INV-2024")
    assert not _SEQUENTIAL_RE.match("Acme Inc")
    assert not _SEQUENTIAL_RE.match("SOW-001-revised")
    assert not _SEQUENTIAL_RE.match("")
    assert not _SEQUENTIAL_RE.match("SOW")
    # purely numeric / no separator -> not a sequential identifier
    assert not _SEQUENTIAL_RE.match("12345")


def test_filter_drops_low_score():
    ents = {
        1: {"id": 1, "kind": "org", "canonical": "A"},
        2: {"id": 2, "kind": "org", "canonical": "B"},
    }
    props = [{"keeper_id": 1, "drop_id": 2, "score": 0.5, "rationale": "x"}]
    safe, skipped = _filter_proposals(
        props,
        min_score=0.85,
        kind_filter=None,
        include_sequential=True,
        entities_by_id=ents,
    )
    assert safe == []
    assert skipped[0]["reason"] == "min_score"


def test_filter_drops_sequential():
    ents = {
        1: {"id": 1, "kind": "project", "canonical": "SOW-001"},
        2: {"id": 2, "kind": "project", "canonical": "SOW-002"},
    }
    props = [{"keeper_id": 1, "drop_id": 2, "score": 0.9, "rationale": "x"}]
    safe, skipped = _filter_proposals(
        props,
        min_score=0.85,
        kind_filter=None,
        include_sequential=False,
        entities_by_id=ents,
    )
    assert safe == []
    assert skipped[0]["reason"] == "sequential_identifier"


def test_filter_keeps_sequential_when_explicitly_allowed():
    """The user can override the sequential guard with ``--include-sequential``."""
    ents = {
        1: {"id": 1, "kind": "project", "canonical": "SOW-001"},
        2: {"id": 2, "kind": "project", "canonical": "SOW-002"},
    }
    props = [{"keeper_id": 1, "drop_id": 2, "score": 0.9, "rationale": "x"}]
    safe, skipped = _filter_proposals(
        props,
        min_score=0.85,
        kind_filter=None,
        include_sequential=True,
        entities_by_id=ents,
    )
    assert len(safe) == 1
    assert skipped == []


def test_filter_keeps_safe():
    ents = {
        1: {"id": 1, "kind": "org", "canonical": "Acme Inc"},
        2: {"id": 2, "kind": "org", "canonical": "Acme"},
    }
    props = [{"keeper_id": 1, "drop_id": 2, "score": 0.9, "rationale": "x"}]
    safe, skipped = _filter_proposals(
        props,
        min_score=0.85,
        kind_filter=None,
        include_sequential=False,
        entities_by_id=ents,
    )
    assert len(safe) == 1
    assert skipped == []


def test_kind_filter():
    ents = {
        1: {"id": 1, "kind": "org", "canonical": "A"},
        2: {"id": 2, "kind": "person", "canonical": "B"},
    }
    props = [{"keeper_id": 1, "drop_id": 2, "score": 0.9, "rationale": "x"}]
    safe, skipped = _filter_proposals(
        props,
        min_score=0.85,
        kind_filter="org",
        include_sequential=True,
        entities_by_id=ents,
    )
    assert safe == []
    assert skipped[0]["reason"] == "kind_mismatch"


def test_missing_entity_skipped():
    """If repo no longer has the id (e.g. concurrent merge), refuse the proposal."""
    ents = {1: {"id": 1, "kind": "org", "canonical": "Acme"}}
    props = [{"keeper_id": 1, "drop_id": 999, "score": 0.95, "rationale": "x"}]
    safe, skipped = _filter_proposals(
        props,
        min_score=0.85,
        kind_filter=None,
        include_sequential=False,
        entities_by_id=ents,
    )
    assert safe == []
    assert skipped[0]["reason"] == "missing_entity"


def test_min_score_wins_over_sequential():
    """Skip reasons are first-match -- low score is checked first."""
    ents = {
        1: {"id": 1, "kind": "project", "canonical": "SOW-001"},
        2: {"id": 2, "kind": "project", "canonical": "SOW-002"},
    }
    props = [{"keeper_id": 1, "drop_id": 2, "score": 0.3, "rationale": "x"}]
    safe, skipped = _filter_proposals(
        props,
        min_score=0.85,
        kind_filter=None,
        include_sequential=False,
        entities_by_id=ents,
    )
    assert safe == []
    # low score is checked first, so that's the surfaced reason
    assert skipped[0]["reason"] == "min_score"
