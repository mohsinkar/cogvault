from typer.testing import CliRunner

from cogvault.__main__ import app
from cogvault.graph.builder import build_graph
from cogvault.paths import vault_dir
from cogvault.storage.sqlite_repo import VaultRepo

runner = CliRunner()


def test_builder_reads_sqlite_and_writes_json(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    vd = vault_dir("v")
    vd.mkdir(parents=True)
    (vd / ".cogvault").mkdir()
    repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
    repo.init()
    a = repo.upsert_entity("person", "Jane Doe")
    b = repo.upsert_entity("org", "ACME")
    repo.insert_edge(a, b, "works-at")

    out = build_graph("v")
    assert len(out["nodes"]) == 2
    assert len(out["edges"]) == 1
    assert (vd / ".cogvault" / "graph.json").exists()


def test_build_graph_cli_writes_artifact(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    runner.invoke(app, ["init"])
    runner.invoke(app, ["vault", "create", "g"])

    vd = vault_dir("g")
    repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
    repo.init()
    a = repo.upsert_entity("person", "Alice")
    b = repo.upsert_entity("org", "BCorp")
    repo.insert_edge(a, b, "affiliated-with")

    r = runner.invoke(app, ["build-graph", "--vault", "g"])
    assert r.exit_code == 0, r.output
    assert "2 nodes" in r.output
    assert "1 edges" in r.output
    assert (vd / ".cogvault" / "graph.json").exists()
