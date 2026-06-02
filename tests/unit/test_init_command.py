from typer.testing import CliRunner

from cogvault.__main__ import app
from cogvault.paths import brain_home, config_path, registry_path

runner = CliRunner()


def test_init_creates_home_skeleton():
    result = runner.invoke(app, ["init"])
    assert result.exit_code == 0
    h = brain_home()
    assert h.exists()
    for sub in ("vaults", "jobs", "logs", "cache/query", "cache/embeddings"):
        assert (h / sub).exists(), f"missing {sub}"
    assert config_path().exists()
    assert registry_path().exists()


def test_init_idempotent():
    runner.invoke(app, ["init"])
    result = runner.invoke(app, ["init"])
    assert result.exit_code == 0
