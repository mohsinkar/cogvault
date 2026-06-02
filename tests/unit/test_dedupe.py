"""Tests for `cogvault dedupe`."""

import orjson
from typer.testing import CliRunner

from cogvault.__main__ import app
from cogvault.paths import vault_dir
from cogvault.storage.sqlite_repo import VaultRepo

runner = CliRunner()


def _seed(vault: str = "d"):
    runner.invoke(app, ["init"])
    runner.invoke(app, ["vault", "create", vault])
    repo = VaultRepo(vault_dir(vault) / ".cogvault" / "db.sqlite")
    repo.init()
    return repo


def test_dedupe_proposes_similar_entities():
    repo = _seed()
    repo.upsert_entity("person", "Jane Doe")
    repo.upsert_entity("person", "Jane M Doe")
    # --script-only keeps unit tests deterministic + offline; the LLM path
    # is exercised by the live smoke documented in the v0.1.5 release notes.
    r = runner.invoke(app, ["dedupe", "--vault", "d", "--script-only"])
    assert r.exit_code == 0, r.stdout
    out = orjson.loads(r.stdout)
    assert out["proposals"]
    assert out["applied"] == 0


def test_dedupe_auto_merges():
    repo = _seed()
    repo.upsert_entity("person", "Jane Doe")
    repo.upsert_entity("person", "Jane M Doe")
    r = runner.invoke(app, ["dedupe", "--vault", "d", "--auto", "--script-only"])
    assert r.exit_code == 0, r.stdout
    out = orjson.loads(r.stdout)
    assert out["applied"] >= 1
    surviving = repo.list_entities()
    assert len(surviving) == 1


def test_dedupe_skips_different_kinds():
    repo = _seed()
    repo.upsert_entity("person", "ACME Corp")
    repo.upsert_entity("org", "ACME Corp")
    # script-only: the SequenceMatcher heuristic explicitly enforces same-kind.
    # (The LLM path may legitimately propose cross-kind merges when a name is
    # obviously mis-classified -- that's a feature, not a bug, but it's a
    # different behavioural surface than this regression test targets.)
    r = runner.invoke(app, ["dedupe", "--vault", "d", "--script-only"])
    assert r.exit_code == 0, r.stdout
    out = orjson.loads(r.stdout)
    # exact-equal canonical but different kinds -> not a proposal
    assert out["proposals"] == []


def test_dedupe_no_proposals_when_unique():
    repo = _seed()
    repo.upsert_entity("person", "Alice")
    repo.upsert_entity("person", "Bob")
    r = runner.invoke(app, ["dedupe", "--vault", "d", "--script-only"])
    assert r.exit_code == 0, r.stdout
    out = orjson.loads(r.stdout)
    assert out["proposals"] == []


def test_merge_appends_alias_and_rewrites_edges():
    repo = _seed()
    a = repo.upsert_entity("person", "Jane Doe")
    b = repo.upsert_entity("person", "Jane M Doe")
    c = repo.upsert_entity("org", "ACME")
    # edge from b -> c
    repo.insert_edge(b, c, "works_at")
    rewrites = repo.merge_entities(a, b)
    assert rewrites >= 1
    surviving = repo.list_entities()
    keeper = [e for e in surviving if e["id"] == a][0]
    assert "Jane M Doe" in (keeper["aliases"] or "")
    # edge now sources from keeper
    edges = repo.list_edges()
    assert any(e["src_entity_id"] == a and e["dst_entity_id"] == c for e in edges)
