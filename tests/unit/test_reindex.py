"""Tests for `cogvault reindex`."""

from typer.testing import CliRunner

from cogvault.__main__ import app
from cogvault.paths import vault_dir
from cogvault.storage.sqlite_repo import VaultRepo

runner = CliRunner()


def _seed(vault: str = "v"):
    runner.invoke(app, ["init"])
    runner.invoke(app, ["vault", "create", vault])
    repo = VaultRepo(vault_dir(vault) / ".cogvault" / "db.sqlite")
    repo.init()
    return repo


def test_reindex_fts_rebuilds():
    repo = _seed("v")
    sid = repo.upsert_source("/a.md", "h", 10, "md")
    repo.insert_chunk(sid, 0, "alpha bravo charlie", 3)
    r = runner.invoke(app, ["reindex", "--vault", "v", "--scope", "fts"])
    assert r.exit_code == 0, r.stdout
    hits = repo.fts_search("alpha", limit=5)
    assert len(hits) == 1


def test_reindex_invalid_scope():
    _seed("v")
    r = runner.invoke(app, ["reindex", "--vault", "v", "--scope", "bogus"])
    assert r.exit_code == 2


def test_reindex_entities_script_only():
    """Pass --script-only explicitly so the test doesn't depend on a
    locally-installed claude/codex CLI. As of v0.1.2 the default is the
    full RunnerPool (see #5h)."""
    repo = _seed("v")
    sid = repo.upsert_source("/a.md", "h", 10, "md")
    repo.insert_chunk(sid, 0, "Jane Doe joined ACME", 4)
    r = runner.invoke(app, ["reindex", "--vault", "v", "--scope", "entities", "--script-only"])
    assert r.exit_code == 0, r.stdout
    ents = repo.list_entities()
    assert any(e["canonical"] == "Jane Doe" for e in ents)


def test_reindex_graph_only():
    repo = _seed("v")
    repo.upsert_entity("person", "Alice")
    repo.upsert_entity("person", "Bob")
    r = runner.invoke(app, ["reindex", "--vault", "v", "--scope", "graph"])
    assert r.exit_code == 0, r.stdout


def test_reindex_vectors_drops_lance():
    """With --no-download the vectors scope reverts to drop-only behaviour.
    As of v0.1.2 (#9) the default re-embeds; here we want to assert the
    drop path still works for offline / CI environments."""
    _seed("v")
    lance = vault_dir("v") / ".cogvault" / "lance"
    assert lance.exists()
    r = runner.invoke(app, ["reindex", "--vault", "v", "--scope", "vectors", "--no-download"])
    assert r.exit_code == 0, r.stdout
    assert not lance.exists()
