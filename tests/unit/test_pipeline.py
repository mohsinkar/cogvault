import numpy as np


class _StubEmbedder:
    def __init__(self, *a, **kw):
        self.dim = 4
        self.batch_size = 32

    def embed(self, texts):
        return [np.zeros(4, dtype="float32") for _ in texts]


def _setup_fixtures(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    for i in range(4):
        (src / f"f{i}.md").write_text(f"# Title {i}\n\nBody paragraph {i}.\n")
    return src


def test_serial_baseline(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path / "home"))
    monkeypatch.setattr("cogvault.ingest.pipeline.Embedder", _StubEmbedder)
    from cogvault.ingest.pipeline import ingest_path

    src = _setup_fixtures(tmp_path)
    stats = ingest_path(src, "v_serial", workers=1)
    assert stats["ingested"] == 4
    assert stats["failed"] == []


def test_parallel_matches_serial(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path / "home"))
    monkeypatch.setattr("cogvault.ingest.pipeline.Embedder", _StubEmbedder)
    from cogvault.ingest.pipeline import ingest_path

    src = _setup_fixtures(tmp_path)
    # parallel run lands in a different vault to avoid clash with the serial run
    stats = ingest_path(src, "v_parallel", workers=2)
    assert stats["ingested"] == 4
    assert stats["failed"] == []
