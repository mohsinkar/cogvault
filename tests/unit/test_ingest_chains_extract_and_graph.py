import numpy as np
import orjson
from typer.testing import CliRunner

from cogvault.__main__ import app
from cogvault.paths import vault_dir

runner = CliRunner()


class _StubEmbedder:
    def __init__(self, *a, **kw):
        self.dim = 4
        self.batch_size = 32

    def embed(self, texts):
        return [np.zeros(4, dtype="float32") for _ in texts]


def test_ingest_chains_extract_entities_and_graph(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    monkeypatch.setattr("cogvault.ingest.pipeline.Embedder", _StubEmbedder)
    monkeypatch.setattr("cogvault.cli.vault.Embedder", _StubEmbedder)
    # v0.1.2 #5h: ingest chain now defaults to the full RunnerPool which
    # would invoke claude/codex if installed. Force claude+codex
    # unavailable in this unit test so the pool falls through to
    # ScriptRunner -- the test asserts the chain wires up, not that the
    # CLI runners work end-to-end (those live in their own suites).
    monkeypatch.setattr(
        "cogvault.runners.claude_cli.ClaudeCliRunner.available",
        lambda self: False,
    )
    monkeypatch.setattr(
        "cogvault.runners.codex_cli.CodexCliRunner.available",
        lambda self: False,
    )

    r0 = runner.invoke(app, ["init"])
    assert r0.exit_code == 0, r0.output
    r1 = runner.invoke(app, ["vault", "create", "chained"])
    assert r1.exit_code == 0, r1.output

    src = tmp_path / "src"
    src.mkdir()
    (src / "doc.md").write_text("Jane Doe joined ACME in 2024. John Smith was there.")

    r = runner.invoke(app, ["ingest", str(src), "--vault", "chained", "--workers", "1"])
    assert r.exit_code == 0, r.output
    out = orjson.loads(r.stdout)
    assert out["ingested"] == 1
    assert "entities_added" in out
    assert out["entities_added"] >= 2  # at least Jane Doe + ACME via ScriptRunner
    assert "graph" in out
    assert out["graph"]["node_count"] >= 2

    # graph.json was actually written
    vd = vault_dir("chained")
    assert (vd / ".cogvault" / "graph.json").exists()
