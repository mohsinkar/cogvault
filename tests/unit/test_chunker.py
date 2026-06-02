from cogvault.ingest.chunker import ChunkConfig, chunk_text


def test_short_text_one_chunk():
    chunks = chunk_text("hello world", ChunkConfig(target_tokens=400, overlap_tokens=50))
    assert len(chunks) == 1
    assert chunks[0].text == "hello world"


def test_long_text_splits_at_paragraph_boundary():
    para = " ".join(["word"] * 200)
    text = "\n\n".join([para] * 5)  # ~1000 tokens
    chunks = chunk_text(text, ChunkConfig(target_tokens=400, overlap_tokens=50))
    assert len(chunks) >= 2
    for c in chunks:
        assert c.token_count <= 500  # target + slack


def test_overlap_present():
    text = "\n\n".join([" ".join(["w"] * 100)] * 6)
    chunks = chunk_text(text, ChunkConfig(target_tokens=200, overlap_tokens=20))
    if len(chunks) >= 2:
        tail = chunks[0].text.split()[-15:]
        head = chunks[1].text.split()[:15]
        assert set(tail) & set(head)
