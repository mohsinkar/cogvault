"""Tests for `cogvault forget`."""

from typer.testing import CliRunner

from cogvault.__main__ import app
from cogvault.paths import vault_dir
from cogvault.storage.sqlite_repo import VaultRepo

runner = CliRunner()


def _seed(vault: str = "f"):
    runner.invoke(app, ["init"])
    runner.invoke(app, ["vault", "create", vault])
    vd = vault_dir(vault)
    repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
    repo.init()
    sid = repo.upsert_source("/x.md", "h1", 100, "md")
    cid = repo.insert_chunk(sid, 0, "hello world", 2)
    return repo, vd, sid, cid


def test_soft_forget_sets_valid_to():
    repo, _, sid, _ = _seed()
    r = runner.invoke(app, ["forget", "/x.md", "--vault", "f"])
    assert r.exit_code == 0, r.stdout
    # filtered by valid_to so get_source_by_path returns None
    assert repo.get_source_by_path("/x.md") is None
    # but row still in table with valid_to set
    with repo._conn() as c:
        row = c.execute("SELECT valid_to FROM sources WHERE id=?", (sid,)).fetchone()
        assert row["valid_to"] is not None


def test_purge_forget_deletes_rows():
    repo, _, sid, cid = _seed()
    r = runner.invoke(app, ["forget", "/x.md", "--vault", "f", "--purge"])
    assert r.exit_code == 0, r.stdout
    with repo._conn() as c:
        assert c.execute("SELECT 1 FROM sources WHERE id=?", (sid,)).fetchone() is None
        assert c.execute("SELECT 1 FROM chunks WHERE id=?", (cid,)).fetchone() is None


def test_forget_missing_source_errors():
    runner.invoke(app, ["init"])
    runner.invoke(app, ["vault", "create", "f"])
    r = runner.invoke(app, ["forget", "/nope", "--vault", "f"])
    assert r.exit_code == 1


def test_forget_by_basename():
    """Source lookup should match on basename if full path not found."""
    repo, _, sid, _ = _seed()
    r = runner.invoke(app, ["forget", "x.md", "--vault", "f"])
    assert r.exit_code == 0, r.stdout
    with repo._conn() as c:
        row = c.execute("SELECT valid_to FROM sources WHERE id=?", (sid,)).fetchone()
        assert row["valid_to"] is not None
