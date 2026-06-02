"""Tests for cogvault root-level flags (--version, etc.)."""

from typer.testing import CliRunner

from cogvault.__main__ import app
from cogvault.version import __version__

runner = CliRunner()


def test_dash_dash_version_works():
    """`cogvault --version` exits 0 and prints the version string."""
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0, result.output
    assert __version__ in result.stdout


def test_dash_v_works():
    """Short flag `-V` also prints the version."""
    result = runner.invoke(app, ["-V"])
    assert result.exit_code == 0
    assert __version__ in result.stdout


def test_subcommand_version_still_works():
    """Back-compat: `cogvault version` subcommand still works."""
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert __version__ in result.stdout
