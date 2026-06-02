import os

import pytest


@pytest.mark.skipif(not os.environ.get("COGVAULT_E2E"), reason="downloads model")
def test_embed_returns_vectors():
    from cogvault.ingest.embedder import Embedder

    e = Embedder("BAAI/bge-small-en-v1.5")
    vecs = e.embed(["hello", "world"])
    assert isinstance(vecs, list)
    assert len(vecs) == 2
    assert vecs[0].shape[0] == e.dim


def test_embedder_dim_known_before_first_call():
    from cogvault.ingest.embedder import Embedder

    e = Embedder("BAAI/bge-small-en-v1.5")
    assert e.dim > 0
