"""Tests for cooperative cancellation via ``cancel.flag``.

Cancellation is checked in two places:

  1. ``ingest_path`` between file boundaries (both serial and parallel)
  2. ``extract_entities_for_vault`` between batches

The flag is just a file in the job dir. Setting it before running the
function should cause an early return with the in-progress stats.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from cogvault.cli.entities import extract_entities_for_vault
from cogvault.ingest.pipeline import ingest_path
from cogvault.jobs.model import Job
from cogvault.paths import vault_dir
from cogvault.storage.sqlite_repo import VaultRepo


class _StubEmbedder:
    """Drop-in for Embedder that returns zero-vectors with no model download."""

    dim = 4
    batch_size = 32

    def __init__(self, *args, **kwargs):
        pass

    def embed(self, texts):
        return [np.zeros(self.dim, dtype="float32") for _ in texts]


def _setup_vault(name: str = "c") -> Path:
    vd = vault_dir(name)
    vd.mkdir(parents=True, exist_ok=True)
    (vd / "notes").mkdir(exist_ok=True)
    (vd / ".cogvault").mkdir(exist_ok=True)
    repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
    repo.init()
    return vd


def test_ingest_respects_pre_set_cancel_flag(tmp_path, monkeypatch):
    monkeypatch.setattr("cogvault.ingest.pipeline.Embedder", _StubEmbedder)
    _setup_vault("c")
    src = tmp_path / "src"
    src.mkdir()
    for i in range(5):
        (src / f"f{i}.md").write_text(f"# t {i}\n\nbody {i}\n")
    job = Job.create("ingest", {"path": str(src), "vault": "c"})
    # set cancel flag BEFORE running
    (job.dir / "cancel.flag").write_text("yes")
    stats = ingest_path(src, "c", job=job, workers=1)
    # serial path: first iteration sees the flag and breaks immediately
    assert stats["ingested"] == 0
    assert stats["cancelled"] is True


def test_ingest_no_cancel_flag_completes(tmp_path, monkeypatch):
    monkeypatch.setattr("cogvault.ingest.pipeline.Embedder", _StubEmbedder)
    _setup_vault("d")
    src = tmp_path / "src"
    src.mkdir()
    for i in range(3):
        (src / f"f{i}.md").write_text(f"# t {i}\n\nbody {i}\n")
    job = Job.create("ingest", {"path": str(src), "vault": "d"})
    stats = ingest_path(src, "d", job=job, workers=1)
    assert stats["cancelled"] is False
    assert stats["ingested"] == 3


def test_extract_entities_respects_cancel_flag():
    vd = _setup_vault("e")
    repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
    sid = repo.upsert_source("/a.md", "h", 10, "md")
    for i in range(5):
        repo.insert_chunk(sid, i, f"Jane Doe {i} ACME", 4)
    job = Job.create("entities", {"vault": "e"})
    (job.dir / "cancel.flag").write_text("yes")
    res = extract_entities_for_vault("e", script_only=True, batch_size=1, job=job)
    assert res["cancelled"] is True
    # nothing extracted because the flag was set before the first batch
    assert res["entities_added"] == 0


def test_extract_entities_without_cancel_runs():
    vd = _setup_vault("f")
    repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
    sid = repo.upsert_source("/a.md", "h", 10, "md")
    repo.insert_chunk(sid, 0, "Jane Doe joined ACME", 4)
    res = extract_entities_for_vault("f", script_only=True, batch_size=10)
    assert res["cancelled"] is False
    assert res["entities_added"] >= 1
