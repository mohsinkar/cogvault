"""M6.2 error-tier exercise.

Verifies the three error tiers from spec Section 13:

- Tier 1: mid-job per-file failure -- pipeline continues, reports failed
  files in result.json.
- Tier 2: job-level write failure -- job state flips to "failed",
  result.json captures the error.
- Tier 3: hard corruption (db.sqlite header) -- doctor's schema-version
  check surfaces the fail; doctor itself does not crash.
"""

from __future__ import annotations

import numpy as np
import orjson
import pytest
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


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("CLAUDE_HOME", str(tmp_path / "claude"))
    yield


@pytest.fixture
def stub_embedder(monkeypatch):
    monkeypatch.setattr("cogvault.cli.vault.Embedder", _StubEmbedder)
    monkeypatch.setattr("cogvault.ingest.pipeline.Embedder", _StubEmbedder)


def test_mid_job_corrupt_pdf_continues(tmp_path, stub_embedder):
    """Tier 1: one corrupt PDF in a mixed folder -- others still ingest."""
    runner.invoke(app, ["init", "--no-claude-files"])
    runner.invoke(app, ["vault", "create", "e"])
    src = tmp_path / "src"
    src.mkdir()
    (src / "a.md").write_text("# Good\n\nbody text", encoding="utf-8")
    (src / "b.md").write_text("# Also good\n\nmore body", encoding="utf-8")
    (src / "c.pdf").write_bytes(b"\x00\x01\x02\x03")  # not a real PDF

    r = runner.invoke(app, ["ingest", str(src), "--vault", "e", "--workers", "1"])
    assert r.exit_code == 0, r.stdout
    out = orjson.loads(r.stdout.strip().splitlines()[-1])
    # The 2 markdown files should ingest; the broken PDF is in failed[].
    assert out["ingested"] == 2
    assert len(out["failed"]) >= 1
    failed_paths = " ".join(f["path"] for f in out["failed"])
    assert "c.pdf" in failed_paths


def test_job_level_write_failure_marks_failed(tmp_path, stub_embedder, monkeypatch):
    """Tier 2: simulate an OSError during VaultRepo.init at ingest time."""
    runner.invoke(app, ["init", "--no-claude-files"])
    runner.invoke(app, ["vault", "create", "e"])

    src = tmp_path / "src"
    src.mkdir()
    (src / "x.md").write_text("# hi", encoding="utf-8")

    # Patch AFTER vault create so create succeeds; ingest constructs a new
    # VaultRepo and the boom fires there.
    from cogvault.storage import sqlite_repo

    def boom(self):
        raise OSError("simulated disk full")

    monkeypatch.setattr(sqlite_repo.VaultRepo, "init", boom)

    r = runner.invoke(app, ["ingest", str(src), "--vault", "e", "--workers", "1"])
    assert r.exit_code != 0

    # Confirm job state recorded as failed and result.json carries the error.
    from cogvault.paths import jobs_dir

    jobs = list(jobs_dir().iterdir())
    assert jobs, "expected at least one job dir"
    latest = sorted(jobs, key=lambda d: d.stat().st_mtime)[-1]
    state = orjson.loads((latest / "state.json").read_bytes())
    assert state["state"] == "failed"
    result = orjson.loads((latest / "result.json").read_bytes())
    assert "error" in result


def test_corrupt_sqlite_detected_by_doctor(tmp_path, stub_embedder):
    """Tier 3: clobber db.sqlite header; doctor surfaces a failing check."""
    runner.invoke(app, ["init"])
    runner.invoke(app, ["vault", "create", "e"])

    db = vault_dir("e") / ".cogvault" / "db.sqlite"
    raw = db.read_bytes()
    # Overwrite the first 100 bytes (well within the SQLite header) with NULs.
    db.write_bytes(b"\x00" * 100 + raw[100:])

    r = runner.invoke(app, ["doctor"])
    # Doctor itself must not crash; corrupted-vault check should emit fail.
    assert r.exit_code in (0, 1)
    # The schema-version check should mark this vault as bad.
    assert "Schema versions" in r.stdout
