from cogvault.retrieval.hybrid import fuse


def test_fuse_combines_two_rankings():
    a = [{"chunk_id": 1, "text": "a"}, {"chunk_id": 2, "text": "b"}]
    b = [{"chunk_id": 2, "text": "b"}, {"chunk_id": 3, "text": "c"}]
    fused = fuse({"vec": a, "fts": b}, {"vec": 0.5, "fts": 0.5}, k=3)
    ids = [f["chunk_id"] for f in fused]
    assert ids[0] == 2  # appears in both, highest fused score
    assert set(ids) == {1, 2, 3}
    for f in fused:
        assert "fused_score" in f


def test_fuse_respects_weights():
    a = [{"chunk_id": 10, "text": "x"}]
    b = [{"chunk_id": 20, "text": "y"}]
    fused = fuse({"vec": a, "fts": b}, {"vec": 1.0, "fts": 0.0}, k=2)
    assert fused[0]["chunk_id"] == 10


def test_fuse_with_empty_ranking_is_safe():
    fused = fuse({"vec": [], "fts": []}, {"vec": 0.5, "fts": 0.5}, k=5)
    assert fused == []
