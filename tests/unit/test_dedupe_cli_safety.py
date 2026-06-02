"""CLI-level integration tests for v0.1.5 dedupe --auto safety guards (#5m).

Drives the Typer app end-to-end with --script-only (so we get
deterministic SequenceMatcher proposals) and asserts the new --auto
filter output shape: ``applied``, ``skipped`` (list with per-proposal
``reason``), and ``skipped_counts`` (bucket).
"""

import orjson
from typer.testing import CliRunner

from cogvault.__main__ import app
from cogvault.paths import vault_dir
from cogvault.storage.sqlite_repo import VaultRepo

runner = CliRunner()


def _seed(vault: str = "filter_test"):
    runner.invoke(app, ["init"])
    runner.invoke(app, ["vault", "create", vault])
    repo = VaultRepo(vault_dir(vault) / ".cogvault" / "db.sqlite")
    repo.init()
    return repo


def test_auto_skips_sequential_identifiers():
    repo = _seed("filt_seq")
    repo.upsert_entity("project", "SOW-001")
    repo.upsert_entity("project", "SOW-002")
    r = runner.invoke(app, ["dedupe", "--vault", "filt_seq", "--auto", "--script-only"])
    assert r.exit_code == 0, r.stdout
    out = orjson.loads(r.stdout)
    assert out["applied"] == 0
    # both SOW entities should survive
    assert len(repo.list_entities()) == 2
    # the sequential skip MUST be visible in the output
    reasons = [s["reason"] for s in out["skipped"]]
    assert "sequential_identifier" in reasons
    assert out["skipped_counts"].get("sequential_identifier", 0) >= 1


def test_auto_applies_safe_merge():
    repo = _seed("filt_safe")
    # 'Jane Doe' vs 'Jane M Doe' is the high-similarity case the existing
    # dedupe tests use -- SequenceMatcher ratio passes the default 0.85.
    repo.upsert_entity("person", "Jane Doe")
    repo.upsert_entity("person", "Jane M Doe")
    r = runner.invoke(app, ["dedupe", "--vault", "filt_safe", "--auto", "--script-only"])
    assert r.exit_code == 0, r.stdout
    out = orjson.loads(r.stdout)
    assert out["applied"] >= 1
    assert len(repo.list_entities()) == 1


def test_auto_skips_low_score_with_high_threshold():
    repo = _seed("filt_score")
    # 'Postgres' vs 'PostgreSQL' is a substring match -> SequenceMatcher
    # ratio ~0.84 which is JUST under our default 0.85. Use a higher
    # threshold to guarantee the skip regardless of platform-specific
    # SequenceMatcher numerics.
    repo.upsert_entity("technology", "Postgres")
    repo.upsert_entity("technology", "PostgreSQL")
    r = runner.invoke(
        app,
        [
            "dedupe",
            "--vault",
            "filt_score",
            "--auto",
            "--script-only",
            "--min-score",
            "0.99",
        ],
    )
    assert r.exit_code == 0, r.stdout
    out = orjson.loads(r.stdout)
    assert out["applied"] == 0
    reasons = [s["reason"] for s in out["skipped"]]
    assert "min_score" in reasons


def test_auto_respects_kind_filter():
    repo = _seed("filt_kind")
    repo.upsert_entity("org", "Acme")
    repo.upsert_entity("org", "Acme Inc")
    repo.upsert_entity("person", "Jane Doe")
    repo.upsert_entity("person", "Jane M Doe")
    r = runner.invoke(
        app,
        [
            "dedupe",
            "--vault",
            "filt_kind",
            "--auto",
            "--script-only",
            "--kind",
            "org",
        ],
    )
    assert r.exit_code == 0, r.stdout
    out = orjson.loads(r.stdout)
    # only org merges applied; person merge should be in skipped
    surviving_kinds = [e["kind"] for e in repo.list_entities()]
    assert surviving_kinds.count("person") == 2
    reasons = [s["reason"] for s in out["skipped"]]
    assert "kind_mismatch" in reasons


def test_no_auto_keeps_existing_output_shape():
    """Without --auto, no skipped/applied filtering happens."""
    repo = _seed("filt_noauto")
    repo.upsert_entity("org", "Acme")
    repo.upsert_entity("org", "Acme Inc")
    r = runner.invoke(app, ["dedupe", "--vault", "filt_noauto", "--script-only"])
    assert r.exit_code == 0, r.stdout
    out = orjson.loads(r.stdout)
    assert out["applied"] == 0
    # without --auto we don't filter -- skipped should not be present
    assert "skipped" not in out
