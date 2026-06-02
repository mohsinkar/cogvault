from typer.testing import CliRunner

from cogvault.__main__ import app
from cogvault.paths import vault_dir
from cogvault.storage.sqlite_repo import VaultRepo

runner = CliRunner()


def test_answer_script_only_returns_citations(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    runner.invoke(app, ["init"])
    runner.invoke(app, ["vault", "create", "qa"])
    vd = vault_dir("qa")
    repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
    repo.init()
    sid = repo.upsert_source("/a.md", "h", 10, "md")
    repo.insert_chunk(sid, 0, "ACME shipped product Foo in 2024", 6)
    repo.insert_chunk(sid, 1, "ACME also shipped product Bar in 2025", 7)
    r = runner.invoke(app, ["answer", "ACME shipped", "--vault", "qa", "--script-only"])
    assert r.exit_code == 0
    import orjson

    out = orjson.loads(r.stdout)
    assert "answer" in out
    assert "citations" in out
    assert len(out["citations"]) >= 1
    # script answerer cites with [^<id>]
    assert "[^" in out["answer"]
