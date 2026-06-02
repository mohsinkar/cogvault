"""reindex --scope vectors re-embeds live chunks (v0.1.2 #9).

Pre-fix the vectors scope only dropped the LanceDB directory and exited
with a "deferred" message. We now drop + walk live chunks + call the
configured embedder + upsert into a fresh LanceDB. ``--no-download``
(and ``COGVAULT_NO_NETWORK=1``) skip the actual embed so offline /
constrained environments keep the old drop-only behaviour.

We monkey-patch the Embedder so tests don't trigger a real fastembed
download. The CLI imports Embedder lazily inside ``_do_vectors`` so we
need to patch the symbol on its source module, not on cli.reindex.
"""

from __future__ import annotations

import numpy as np
from typer.testing import CliRunner

from cogvault.__main__ import app
from cogvault.paths import vault_dir
from cogvault.storage.lance_repo import LanceRepo
from cogvault.storage.sqlite_repo import VaultRepo

runner = CliRunner()


class _StubEmbedder:
    """Stand-in embedder: deterministic, no network."""

    def __init__(self, model_name, batch_size=64):
        self.model_name = model_name
        self.batch_size = batch_size
        self.dim = 4

    def embed(self, texts):
        return [np.zeros(4, dtype="float32") for _ in texts]


def _seed_vault(name="reembed"):
    runner.invoke(app, ["init"])
    runner.invoke(app, ["vault", "create", name])
    repo = VaultRepo(vault_dir(name) / ".cogvault" / "db.sqlite")
    repo.init()
    sid = repo.upsert_source("/x/a.md", "h", 10, "md")
    for i in range(5):
        repo.insert_chunk(sid, i, f"chunk text {i}", 3)
    return repo


def test_reindex_vectors_reembeds_all_chunks(monkeypatch):
    monkeypatch.setattr("cogvault.ingest.embedder.Embedder", _StubEmbedder)
    repo = _seed_vault("reembed_a")
    assert repo.count_chunks() == 5

    r = runner.invoke(app, ["reindex", "--vault", "reembed_a", "--scope", "vectors"])
    assert r.exit_code == 0, r.stdout

    lance_path = vault_dir("reembed_a") / ".cogvault" / "lance"
    assert lance_path.exists()
    lance = LanceRepo(lance_path)
    lance.init(dim=4)
    assert lance.count() == 5


def test_reindex_vectors_no_download_skips_embed(monkeypatch):
    """With --no-download, only the drop happens; no Embedder is built."""

    # If anything constructs the embedder we'll know -- raise on init.
    def _boom(*a, **k):
        raise RuntimeError("embedder constructed despite --no-download")

    monkeypatch.setattr("cogvault.ingest.embedder.Embedder", _boom)
    _seed_vault("reembed_b")
    r = runner.invoke(
        app,
        ["reindex", "--vault", "reembed_b", "--scope", "vectors", "--no-download"],
    )
    assert r.exit_code == 0, r.stdout
    assert "no-download" in r.stdout


def test_reindex_vectors_env_var_skips_embed(monkeypatch):
    def _boom(*a, **k):
        raise RuntimeError("embedder constructed despite COGVAULT_NO_NETWORK")

    monkeypatch.setattr("cogvault.ingest.embedder.Embedder", _boom)
    monkeypatch.setenv("COGVAULT_NO_NETWORK", "1")
    _seed_vault("reembed_c")
    r = runner.invoke(app, ["reindex", "--vault", "reembed_c", "--scope", "vectors"])
    assert r.exit_code == 0, r.stdout
    assert "no-download" in r.stdout
