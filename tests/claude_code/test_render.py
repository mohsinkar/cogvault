from cogvault.claude_code.writer import claude_home, write_all_artifacts


def test_writes_all_categories(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_HOME", str(tmp_path / "claude"))
    result = write_all_artifacts()
    assert len(result["written"]) > 0
    # 6 agents + 25 skills + 13 commands = 44 files
    assert len(result["written"]) >= 44
    home = claude_home()
    assert (home / "agents").exists()
    assert (home / "skills" / "cogvault").exists()
    assert (home / "commands" / "cogvault").exists()


def test_rerun_is_idempotent(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_HOME", str(tmp_path / "claude"))
    r1 = write_all_artifacts()
    r2 = write_all_artifacts()
    assert len(r2["written"]) == 0
    assert len(r2["skipped"]) >= len(r1["written"])


def test_user_edited_file_preserved(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_HOME", str(tmp_path / "claude"))
    write_all_artifacts()
    home = claude_home()
    # Pick the first agent file, strip the managed marker, append text.
    sample = next((home / "agents").glob("*.md"))
    original = sample.read_text(encoding="utf-8")
    user_edit = "\n\n# user appended\n" + original.split("\n", 1)[1]
    sample.write_text(user_edit, encoding="utf-8")
    r = write_all_artifacts()
    assert str(sample) in r["would_overwrite"]
    assert sample.read_text(encoding="utf-8").startswith("\n\n# user appended")


def test_refresh_overwrites_user_edits(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_HOME", str(tmp_path / "claude"))
    write_all_artifacts()
    home = claude_home()
    sample = next((home / "agents").glob("*.md"))
    sample.write_text("user wiped", encoding="utf-8")
    r = write_all_artifacts(refresh=True)
    assert str(sample) in r["written"]
    assert sample.read_text(encoding="utf-8").startswith("# cogvault: managed v")
