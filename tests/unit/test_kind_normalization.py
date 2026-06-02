"""v0.3.0 #5n: kind vocabulary normalization.

Per-chunk entity extraction without a shared vocabulary produces kind
inconsistencies across a vault -- the SAME canonical name gets a different
``kind`` in different chunks (e.g. "PostgreSQL" extracted as ``technology`` in
one chunk and ``system`` in another). dedupe correctly refuses to merge across
kinds, so these linger as split nodes.

``normalize_kinds_for_vault`` reconciles entities whose *normalized* canonical
(lowercased, punctuation/whitespace collapsed) collides across multiple kinds,
folding the minority kinds into the majority kind (deterministic alphabetical
tiebreak). When folding produces an exact (kind, canonical) duplicate it merges
the rows so edges are preserved.

Fuzzy cross-spelling reconciliation ("Postgres" vs "PostgreSQL", different
normalized keys) remains a dedupe concern -- but once kinds agree, dedupe can
then merge them.
"""

from __future__ import annotations

from typer.testing import CliRunner

from cogvault.__main__ import app
from cogvault.cli.normalize import normalize_kinds_for_vault
from cogvault.paths import vault_dir
from cogvault.storage.sqlite_repo import VaultRepo

cli_runner = CliRunner()


def _seed_vault(name: str):
    cli_runner.invoke(app, ["init", "--no-claude-files"])
    cli_runner.invoke(app, ["vault", "create", name])
    repo = VaultRepo(vault_dir(name) / ".cogvault" / "db.sqlite")
    repo.init()
    return repo


def test_no_change_when_kinds_consistent(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    repo = _seed_vault("v1")
    repo.upsert_entity("org", "ACME", [])
    repo.upsert_entity("person", "Jane Doe", [])

    summary = normalize_kinds_for_vault("v1")
    assert summary["groups_reconciled"] == 0
    assert summary["entities_updated"] == 0
    assert summary["entities_merged"] == 0


def test_majority_kind_wins_and_minority_folds(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    repo = _seed_vault("v1")
    # Same normalized key "acme": org appears twice, location once.
    repo.upsert_entity("org", "ACME", [])
    repo.upsert_entity("org", "Acme", [])
    repo.upsert_entity("location", "acme", [])

    summary = normalize_kinds_for_vault("v1")
    assert summary["groups_reconciled"] == 1
    assert summary["entities_updated"] == 1  # the location row folded to org

    kinds = {(e["kind"], e["canonical"]) for e in repo.list_entities()}
    # No more 'location' for acme; it became 'org'.
    assert ("location", "acme") not in kinds
    assert ("org", "acme") in kinds


def test_exact_canonical_dup_is_merged_not_duplicated(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    repo = _seed_vault("v1")
    repo.upsert_entity("technology", "PostgreSQL", [])
    sys_id = repo.upsert_entity("system", "PostgreSQL", [])
    # An edge anchored on the system node must survive the merge.
    other = repo.upsert_entity("project", "Claims Portal", [])
    repo.insert_edge(sys_id, other, "uses", evidence_chunk_id=None)

    summary = normalize_kinds_for_vault("v1")
    assert summary["groups_reconciled"] == 1
    assert summary["entities_merged"] == 1

    live = repo.list_entities()
    pg = [e for e in live if e["canonical"] == "PostgreSQL"]
    assert len(pg) == 1, pg
    # Deterministic alphabetical tiebreak: 'system' < 'technology'.
    assert pg[0]["kind"] == "system"
    # Edge preserved (rewritten onto the surviving node).
    assert any(ed["kind"] == "uses" for ed in repo.list_edges())


def test_cli_command_emits_summary(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    repo = _seed_vault("v1")
    repo.upsert_entity("technology", "Redis", [])
    repo.upsert_entity("system", "Redis", [])

    r = cli_runner.invoke(app, ["normalize-kinds", "--vault", "v1"])
    assert r.exit_code == 0, r.output
    assert "groups_reconciled" in r.output
