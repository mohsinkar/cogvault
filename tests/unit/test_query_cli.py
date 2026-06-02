from typer.testing import CliRunner

from cogvault.__main__ import app
from cogvault.paths import vault_dir
from cogvault.storage.sqlite_repo import VaultRepo

runner = CliRunner()


def test_query_fts_mode(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    runner.invoke(app, ["init"])
    runner.invoke(app, ["vault", "create", "qtest"])
    vd = vault_dir("qtest")
    repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
    repo.init()
    sid = repo.upsert_source("/a.md", "h", 10, "md")
    repo.insert_chunk(sid, 0, "the quick brown fox", 4)
    r = runner.invoke(app, ["query", "quick fox", "--vault", "qtest", "--mode", "fts"])
    assert r.exit_code == 0
    assert "results" in r.stdout
    assert "quick" in r.stdout
