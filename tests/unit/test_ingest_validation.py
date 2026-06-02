"""Tests for cogvault ingest CLI argument validation (path existence)."""

import json

from typer.testing import CliRunner

from cogvault.__main__ import app

runner = CliRunner()


def test_ingest_missing_path_exits_1(tmp_path, monkeypatch):
    """Ingesting a non-existent path returns exit 1 with structured error JSON."""
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path / "brain"))
    # path that definitely doesn't exist
    bogus = tmp_path / "does-not-exist-anywhere"
    result = runner.invoke(app, ["ingest", str(bogus), "--vault", "tv"])
    assert result.exit_code == 1, result.output
    payload = json.loads(result.stdout.strip().splitlines()[-1])
    assert payload.get("error") == "path does not exist"
    assert str(bogus) in payload.get("path", "")


def test_ingest_empty_dir_emits_warning(tmp_path, monkeypatch):
    """Ingesting a dir with no supported files surfaces a warning in the result."""
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path / "brain"))
    empty = tmp_path / "empty"
    empty.mkdir()
    result = runner.invoke(app, ["ingest", str(empty), "--vault", "tv"])
    # Should NOT exit 1 — empty dir is not a hard error, just a warning.
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout.strip().splitlines()[-1])
    assert "warning" in payload, payload
    assert "no supported files" in payload["warning"]
