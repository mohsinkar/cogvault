from typer.testing import CliRunner

from cogvault.__main__ import app
from cogvault.claude_code.writer import claude_home

runner = CliRunner()


def test_full_install_writes_44_files(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path / "brain"))
    monkeypatch.setenv("CLAUDE_HOME", str(tmp_path / "claude"))
    r = runner.invoke(app, ["init"])
    assert r.exit_code == 0, r.output
    home = claude_home()
    agents = list((home / "agents").glob("*.md"))
    skills = list((home / "skills" / "cogvault").glob("*.md"))
    commands = list((home / "commands" / "cogvault").glob("*.md"))
    assert len(agents) == 6
    assert len(skills) == 25
    assert len(commands) == 13


def test_init_idempotent_preserves_user_edits(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path / "brain"))
    monkeypatch.setenv("CLAUDE_HOME", str(tmp_path / "claude"))
    runner.invoke(app, ["init"])
    home = claude_home()
    sample = next((home / "agents").glob("*.md"))
    original_text = sample.read_text(encoding="utf-8")
    # Drop the managed marker line and append a user-authored note.
    user_edited = original_text.split("\n", 1)[1] + "\n# user note"
    sample.write_text(user_edited, encoding="utf-8")
    r2 = runner.invoke(app, ["init"])
    assert r2.exit_code == 0, r2.output
    assert "user note" in sample.read_text(encoding="utf-8")


def test_init_with_no_claude_files_skips_artifacts(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path / "brain"))
    monkeypatch.setenv("CLAUDE_HOME", str(tmp_path / "claude"))
    r = runner.invoke(app, ["init", "--no-claude-files"])
    assert r.exit_code == 0, r.output
    home = claude_home()
    assert not (home / "agents").exists() or not list((home / "agents").glob("*.md"))
