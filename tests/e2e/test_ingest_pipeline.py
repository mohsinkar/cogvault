import os

import pytest
from typer.testing import CliRunner

from cogvault.__main__ import app

runner = CliRunner()


@pytest.mark.skipif(not os.environ.get("COGVAULT_E2E"), reason="downloads embedder")
def test_full_ingest_md_fixtures(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    runner.invoke(app, ["init"])
    runner.invoke(app, ["vault", "create", "smoke"])
    fix = os.path.join(os.path.dirname(__file__), "..", "fixtures", "sample-md")
    r = runner.invoke(app, ["ingest", fix, "--vault", "smoke"])
    assert r.exit_code == 0
    assert "ingested" in r.stdout
