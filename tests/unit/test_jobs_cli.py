"""Tests for `cogvault jobs` subcommands."""

import orjson
from typer.testing import CliRunner

from cogvault.__main__ import app
from cogvault.jobs.model import Job
from cogvault.paths import jobs_dir

runner = CliRunner()


def test_jobs_list_empty():
    r = runner.invoke(app, ["jobs", "list"])
    assert r.exit_code == 0, r.stdout
    assert orjson.loads(r.stdout) == []


def test_jobs_list_populated():
    j = Job.create("ingest", {"path": "/x", "vault": "v"})
    r = runner.invoke(app, ["jobs", "list"])
    assert r.exit_code == 0, r.stdout
    out = orjson.loads(r.stdout)
    assert len(out) == 1
    assert out[0]["id"] == j.id
    assert out[0]["kind"] == "ingest"
    assert out[0]["state"] == "queued"


def test_jobs_show_present():
    j = Job.create("ingest", {"path": "/x", "vault": "v"})
    r = runner.invoke(app, ["jobs", "show", j.id])
    assert r.exit_code == 0, r.stdout
    out = orjson.loads(r.stdout)
    assert out["id"] == j.id
    assert out["state"] == "queued"


def test_jobs_show_missing():
    r = runner.invoke(app, ["jobs", "show", "does-not-exist"])
    assert r.exit_code == 1


def test_jobs_cancel_writes_flag():
    j = Job.create("ingest", {"path": "/x", "vault": "v"})
    r = runner.invoke(app, ["jobs", "cancel", j.id])
    assert r.exit_code == 0, r.stdout
    assert (jobs_dir() / j.id / "cancel.flag").exists()


def test_jobs_cancel_missing():
    r = runner.invoke(app, ["jobs", "cancel", "does-not-exist"])
    assert r.exit_code == 1
