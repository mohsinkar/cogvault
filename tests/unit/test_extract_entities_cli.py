from typer.testing import CliRunner

from cogvault.__main__ import app
from cogvault.paths import vault_dir
from cogvault.storage.sqlite_repo import VaultRepo

runner = CliRunner()


def test_extract_entities_script_only_persists_entities(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    r0 = runner.invoke(app, ["init"])
    assert r0.exit_code == 0, r0.output
    r1 = runner.invoke(app, ["vault", "create", "smoke"])
    assert r1.exit_code == 0, r1.output

    # Seed a chunk directly
    vd = vault_dir("smoke")
    repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
    repo.init()
    sid = repo.upsert_source("/x/a.md", "h1", 100, "md")
    repo.insert_chunk(sid, 0, "Jane Doe joined ACME in 2024.", 6)

    r = runner.invoke(app, ["extract-entities", "--vault", "smoke", "--script-only"])
    assert r.exit_code == 0, r.output

    ents = repo.list_entities()
    canonicals = {(e["kind"], e["canonical"]) for e in ents}
    assert ("person", "Jane Doe") in canonicals
    assert ("org", "ACME") in canonicals


def test_extract_entities_empty_vault(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    runner.invoke(app, ["init"])
    runner.invoke(app, ["vault", "create", "empty"])

    r = runner.invoke(app, ["extract-entities", "--vault", "empty", "--script-only"])
    assert r.exit_code == 0, r.output
    assert "entities_added" in r.output
