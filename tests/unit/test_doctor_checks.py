import numpy as np
import pytest
from typer.testing import CliRunner

from cogvault.__main__ import app
from cogvault.doctor.checks import (
    ALL_CHECKS,
    check_brain_home_writable,
    check_cache_health,
    check_claude_artifacts,
    check_disk_space,
    check_environment,
    check_graph_freshness,
    check_index_integrity,
    check_orphan_jobs,
    check_registry_consistency,
    check_runner_availability,
    check_schema_versions,
)

runner = CliRunner()


class _StubEmbedder:
    def __init__(self, *a, **kw):
        self.dim = 4
        self.batch_size = 32

    def embed(self, texts):
        return [np.zeros(4, dtype="float32") for _ in texts]


@pytest.fixture
def patched_claude_home(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_HOME", str(tmp_path / "claude"))
    return tmp_path / "claude"


@pytest.fixture
def patched_embedder(monkeypatch):
    monkeypatch.setattr("cogvault.cli.vault.Embedder", _StubEmbedder)
    monkeypatch.setattr("cogvault.ingest.pipeline.Embedder", _StubEmbedder)


# --- Original 3 checks --------------------------------------------------


def test_environment_reports_python_and_version():
    res = check_environment()
    assert res.status == "ok"
    assert "Python" in res.detail
    assert "cogvault" in res.detail


def test_brain_home_writable_after_init(patched_claude_home):
    runner.invoke(app, ["init", "--no-claude-files"])
    res = check_brain_home_writable()
    assert res.status == "ok"


def test_disk_space_check_returns_ok_or_warn():
    res = check_disk_space()
    assert res.status in ("ok", "warn")


# --- Runner availability ------------------------------------------------


def test_runner_availability_returns_status(monkeypatch):
    # Force both CLIs unavailable
    from cogvault.runners import claude_cli, codex_cli

    monkeypatch.setattr(claude_cli.ClaudeCliRunner, "available", lambda self: False)
    monkeypatch.setattr(codex_cli.CodexCliRunner, "available", lambda self: False)
    res = check_runner_availability()
    assert res.status == "warn"
    assert "script_runner" in res.detail


def test_runner_availability_ok_when_claude_present(monkeypatch):
    from cogvault.runners import claude_cli, codex_cli

    monkeypatch.setattr(claude_cli.ClaudeCliRunner, "available", lambda self: True)
    monkeypatch.setattr(codex_cli.CodexCliRunner, "available", lambda self: False)
    res = check_runner_availability()
    assert res.status == "ok"
    assert "claude" in res.detail


# --- Schema version check -----------------------------------------------


def test_schema_version_check_no_vaults(patched_claude_home):
    runner.invoke(app, ["init", "--no-claude-files"])
    res = check_schema_versions()
    assert res.status == "ok"
    assert "no vaults" in res.detail


def test_schema_version_check_passes_after_init(patched_claude_home, patched_embedder):
    runner.invoke(app, ["init", "--no-claude-files"])
    runner.invoke(app, ["vault", "create", "v1"])
    res = check_schema_versions()
    assert res.status == "ok"


def test_schema_version_check_detects_corrupt(patched_claude_home, patched_embedder):
    from cogvault.paths import vault_dir

    runner.invoke(app, ["init", "--no-claude-files"])
    runner.invoke(app, ["vault", "create", "v1"])
    db = vault_dir("v1") / ".cogvault" / "db.sqlite"
    db.write_bytes(b"\x00" * 200)
    res = check_schema_versions()
    assert res.status == "fail"


# --- Other per-vault checks ---------------------------------------------


def test_index_integrity_after_init(patched_claude_home, patched_embedder):
    runner.invoke(app, ["init", "--no-claude-files"])
    runner.invoke(app, ["vault", "create", "v1"])
    res = check_index_integrity()
    # Fresh vault: 0 chunks both sides => ok
    assert res.status == "ok"


def test_graph_freshness_no_snapshot(patched_claude_home, patched_embedder):
    runner.invoke(app, ["init", "--no-claude-files"])
    runner.invoke(app, ["vault", "create", "v1"])
    res = check_graph_freshness()
    # No graph.json file => skipped, ok
    assert res.status == "ok"


def test_orphan_jobs_check(patched_claude_home):
    runner.invoke(app, ["init", "--no-claude-files"])
    res = check_orphan_jobs()
    assert res.status == "ok"


# --- Claude artifacts check ---------------------------------------------


def test_claude_artifacts_check_missing(patched_claude_home):
    # ~/.claude doesn't exist yet
    res = check_claude_artifacts()
    assert res.status == "warn"


def test_claude_artifacts_check_after_init(patched_claude_home):
    runner.invoke(app, ["init"])  # writes ~/.claude artifacts
    res = check_claude_artifacts()
    assert res.status == "ok"


# --- Registry consistency -----------------------------------------------


def test_registry_consistency_no_vaults(patched_claude_home):
    runner.invoke(app, ["init", "--no-claude-files"])
    res = check_registry_consistency()
    assert res.status == "ok"


def test_registry_consistency_detects_missing_dir(patched_claude_home, patched_embedder):
    import shutil

    from cogvault.paths import vault_dir

    runner.invoke(app, ["init", "--no-claude-files"])
    runner.invoke(app, ["vault", "create", "v1"])
    shutil.rmtree(vault_dir("v1"))
    res = check_registry_consistency()
    assert res.status == "warn"


# --- Cache placeholder --------------------------------------------------


def test_cache_health_reports_not_implemented():
    # The cache check is a placeholder; it must report an honest non-pass
    # status rather than a false-green "ok".
    result = check_cache_health()
    assert result.status == "warn"
    assert "not implemented" in result.detail.lower()


# --- doctor CLI integration ---------------------------------------------


def test_all_checks_count():
    # 3 original + 8 new = 11
    assert len(ALL_CHECKS) == 11


def test_doctor_exits_zero_when_all_ok(patched_claude_home):
    runner.invoke(app, ["init"])
    r = runner.invoke(app, ["doctor"])
    assert r.exit_code == 0


def test_doctor_exits_one_when_any_fail(patched_claude_home, patched_embedder):
    from cogvault.paths import vault_dir

    runner.invoke(app, ["init"])
    runner.invoke(app, ["vault", "create", "v1"])
    db = vault_dir("v1") / ".cogvault" / "db.sqlite"
    db.write_bytes(b"\x00" * 200)
    r = runner.invoke(app, ["doctor"])
    assert r.exit_code == 1


def test_doctor_fix_invokes_registered_fixer(patched_claude_home, monkeypatch):
    from cogvault.doctor import fixes as fixes_mod
    from cogvault.doctor.checks import CheckResult

    called = {"n": 0}

    def fake_check():
        return CheckResult("Brain home", "fail", "simulated")

    monkeypatch.setattr("cogvault.doctor.checks.ALL_CHECKS", [fake_check])
    # Also patch the import target used inside doctor CLI:
    monkeypatch.setattr("cogvault.cli.doctor.ALL_CHECKS", [fake_check])

    def fake_fixer(_r):
        called["n"] += 1
        return True

    monkeypatch.setattr(fixes_mod, "FIX_REGISTRY", {"Brain home": fake_fixer})
    r = runner.invoke(app, ["doctor", "--fix"])
    assert called["n"] == 1
    assert r.exit_code == 1  # still fails (next run authoritative)
