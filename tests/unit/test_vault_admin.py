"""Tests for `cogvault vault {rebuild,export,link,delete}`."""

import orjson
from typer.testing import CliRunner

from cogvault.__main__ import app
from cogvault.paths import vault_dir
from cogvault.storage.registry import Registry

runner = CliRunner()


def _init():
    runner.invoke(app, ["init"])


def test_vault_link():
    _init()
    runner.invoke(app, ["vault", "create", "a"])
    runner.invoke(app, ["vault", "create", "b"])
    r = runner.invoke(app, ["vault", "link", "a", "b"])
    assert r.exit_code == 0, r.stdout
    reg = Registry.load()
    assert "b" in reg.links_for("a")


def test_vault_export(tmp_path):
    _init()
    runner.invoke(app, ["vault", "create", "e"])
    dst = tmp_path / "exported"
    r = runner.invoke(app, ["vault", "export", "e", "--out", str(dst)])
    assert r.exit_code == 0, r.stdout
    assert dst.exists()
    assert (dst / ".cogvault").exists()


def test_vault_export_missing(tmp_path):
    _init()
    r = runner.invoke(app, ["vault", "export", "nope", "--out", str(tmp_path / "x")])
    assert r.exit_code == 1


def test_vault_delete_soft():
    _init()
    runner.invoke(app, ["vault", "create", "d"])
    r = runner.invoke(app, ["vault", "delete", "d"])
    assert r.exit_code == 0, r.stdout
    out = orjson.loads(r.stdout)
    assert out["removed"] == "d"
    assert out["purged"] is False
    # registry no longer mentions it
    assert all(v["name"] != "d" for v in Registry.load().vaults())
    # dir still exists (soft delete)
    assert vault_dir("d").exists()


def test_vault_delete_purge():
    _init()
    runner.invoke(app, ["vault", "create", "p"])
    vd = vault_dir("p")
    assert vd.exists()
    r = runner.invoke(app, ["vault", "delete", "p", "--purge"])
    assert r.exit_code == 0, r.stdout
    out = orjson.loads(r.stdout)
    assert out["purged"] is True
    assert not vd.exists()


def test_vault_rebuild():
    _init()
    runner.invoke(app, ["vault", "create", "r"])
    r = runner.invoke(app, ["vault", "rebuild", "r"])
    assert r.exit_code == 0, r.stdout
