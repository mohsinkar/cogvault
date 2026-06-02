"""Parallel ingest emits a running done/total counter (v0.1.2 #10).

Pre-fix the parallel ``as_completed`` loop only emitted ``stage=ingested``
per terminal future state with no running counter, while the serial loop
emitted ``stage=parse done=N total=T`` per file. Now both paths produce
the same counter so progress bars / ETAs work uniformly.
"""

from __future__ import annotations

import numpy as np
import orjson

from cogvault.jobs.model import Job


class _StubEmbedder:
    def __init__(self, *a, **kw):
        self.dim = 4
        self.batch_size = 32

    def embed(self, texts):
        return [np.zeros(4, dtype="float32") for _ in texts]


def _read_progress(job) -> list[dict]:
    path = job.dir / "progress.jsonl"
    if not path.exists():
        return []
    out = []
    with open(path, "rb") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            out.append(orjson.loads(line))
    return out


def test_parallel_progress_has_running_done_counter(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path / "home"))
    monkeypatch.setattr("cogvault.ingest.pipeline.Embedder", _StubEmbedder)
    from cogvault.ingest.pipeline import ingest_path

    src = tmp_path / "src"
    src.mkdir()
    n_files = 6
    for i in range(n_files):
        (src / f"f{i}.md").write_text(f"# Title {i}\n\nBody paragraph {i}.\n")

    job = Job.create("ingest", {"path": str(src), "vault": "p_progress"})
    stats = ingest_path(src, "p_progress", job=job, workers=2)
    assert stats["ingested"] == n_files

    events = _read_progress(job)
    # Every terminal stage event (ingested / parse skipped / parse failed
    # / error) under the parallel path must carry done + total.
    terminal_events = [
        e
        for e in events
        if e.get("stage") in ("ingested", "parse", "error") and ("done" in e and "total" in e)
    ]
    assert terminal_events, f"no progress events with done/total found in {events!r}"
    # The final terminal event should report done == n_files.
    assert any(e["done"] == n_files for e in terminal_events), (
        f"never saw done={n_files} -- events: {[e.get('done') for e in terminal_events]}"
    )
    # And every reported total must match the file count.
    for e in terminal_events:
        assert e["total"] == n_files
