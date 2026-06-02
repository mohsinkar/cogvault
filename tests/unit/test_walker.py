def test_walk_lists_files(tmp_path):
    (tmp_path / "a.txt").write_text("hi")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "b.pdf").write_bytes(b"%PDF-")
    from cogvault.ingest.walker import walk

    files = list(walk(tmp_path))
    assert len(files) == 2


def test_walk_skips_hidden_and_ignored(tmp_path):
    (tmp_path / ".hidden").write_text("x")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "x.js").write_text("x")
    (tmp_path / "ok.md").write_text("ok")
    from cogvault.ingest.walker import walk

    paths = [p.name for p in walk(tmp_path)]
    assert paths == ["ok.md"]


def test_content_hash_deterministic(tmp_path):
    f = tmp_path / "a.txt"
    f.write_bytes(b"hello")
    from cogvault.ingest.walker import content_hash

    h1 = content_hash(f)
    h2 = content_hash(f)
    assert h1 == h2 and len(h1) == 64
