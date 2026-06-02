"""v0.3.0 #5o: Lane 2 throughput.

The old extract_entities_for_vault was a sequential per-chunk loop that also
re-listed ALL entities and ALL edges once PER entity/edge -- O(N^2) DB scans
that dominated the ~3-hour real-codebase ingest. The rewrite:

  1. batches entity extraction (batch_size chunks per LLM call) and maps each
     entity back to its source chunk(s) via the response's ``chunk_indices``;
  2. fans the LLM calls out across a ThreadPoolExecutor (subprocess I/O
     releases the GIL) while keeping all SQLite writes on the calling thread;
  3. loads the existing-entity / existing-edge sets ONCE, not per row.

These tests pin the observable behaviors: correct chunk provenance under
batching, real concurrency, and the absence of the quadratic listing.
"""

from __future__ import annotations

import time

from cogvault.cli.entities import _resolve_workers, extract_entities_for_vault
from cogvault.paths import vault_dir
from cogvault.runners.base import RunnerResult
from cogvault.storage.sqlite_repo import VaultRepo


def _seed(repo: VaultRepo, texts: list[str]) -> list[int]:
    sid = repo.upsert_source("/x/a.md", "h1", 100, "md")
    ids = []
    for i, t in enumerate(texts):
        ids.append(repo.insert_chunk(sid, i, t, len(t.split())))
    return ids


def _claude_available(monkeypatch):
    monkeypatch.setattr("cogvault.runners.codex_cli.CodexCliRunner.available", lambda self: False)
    monkeypatch.setattr("cogvault.runners.claude_cli.ClaudeCliRunner.available", lambda self: True)


def test_batched_extraction_maps_entities_to_correct_chunks(tmp_path, monkeypatch):
    """Two chunks extracted in ONE batched call; chunk_indices must route each
    entity to its real chunk_id so per-chunk edges carry correct evidence."""
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    vd = vault_dir("v1")
    (vd / ".cogvault").mkdir(parents=True, exist_ok=True)
    repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
    repo.init()
    chunk_ids = _seed(
        repo,
        ["Alpha Corp builds Widget.", "Beta Inc ships Gadget."],
    )

    _claude_available(monkeypatch)

    captured = {"entity_calls": 0, "blocks": []}

    def fake_invoke(self, req):
        if req.persona == "entity_extractor":
            captured["entity_calls"] += 1
            captured["blocks"].append(req.input.get("prompt", ""))
            return RunnerResult(
                output={
                    "entities": [
                        {
                            "kind": "organization",
                            "canonical_name": "Alpha Corp",
                            "chunk_indices": [0],
                        },
                        {"kind": "project", "canonical_name": "Widget", "chunk_indices": [0]},
                        {
                            "kind": "organization",
                            "canonical_name": "Beta Inc",
                            "chunk_indices": [1],
                        },
                        {"kind": "project", "canonical_name": "Gadget", "chunk_indices": [1]},
                    ]
                },
                runner=self.name,
                duration_ms=1,
            )
        # edge_inferrer: each chunk has exactly 2 entities -> pair_idx 0.
        return RunnerResult(
            output={"edges": [{"pair_idx": 0, "edge_type": "uses"}]},
            runner=self.name,
            duration_ms=1,
        )

    monkeypatch.setattr("cogvault.runners.claude_cli.ClaudeCliRunner.invoke", fake_invoke)

    summary = extract_entities_for_vault("v1", batch_size=10)
    assert summary["entities_added"] == 4, summary

    # Both chunks went out in a single batched extraction call.
    assert captured["entity_calls"] == 1, captured
    assert "## Chunk 0" in captured["blocks"][0]
    assert "## Chunk 1" in captured["blocks"][0]

    # Build a canonical -> id map and check each edge's evidence chunk.
    ents = {e["canonical"]: e["id"] for e in repo.list_entities()}
    edges = repo.list_edges()
    by_pair = {(e["src_entity_id"], e["dst_entity_id"]): e["evidence_chunk_id"] for e in edges}
    # Alpha Corp <-> Widget edge must cite chunk 0; Beta <-> Gadget chunk 1.
    alpha_widget = by_pair.get((ents["Alpha Corp"], ents["Widget"])) or by_pair.get(
        (ents["Widget"], ents["Alpha Corp"])
    )
    beta_gadget = by_pair.get((ents["Beta Inc"], ents["Gadget"])) or by_pair.get(
        (ents["Gadget"], ents["Beta Inc"])
    )
    assert alpha_widget == chunk_ids[0], (alpha_widget, chunk_ids)
    assert beta_gadget == chunk_ids[1], (beta_gadget, chunk_ids)


def test_lane2_runs_extractions_concurrently(tmp_path, monkeypatch):
    """6 single-chunk extraction calls, each sleeping; with parallelism the
    wall time must be well under the sequential sum."""
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    monkeypatch.setenv("COGVAULT_LANE2_WORKERS", "6")
    vd = vault_dir("v1")
    (vd / ".cogvault").mkdir(parents=True, exist_ok=True)
    repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
    repo.init()
    _seed(repo, [f"Solo Entity {i} stands alone." for i in range(6)])

    _claude_available(monkeypatch)

    DELAY = 0.15

    def fake_invoke(self, req):
        if req.persona == "entity_extractor":
            time.sleep(DELAY)
            return RunnerResult(
                output={
                    "entities": [
                        {"kind": "person", "canonical_name": "Solo Entity", "chunk_indices": [0]}
                    ]
                },
                runner=self.name,
                duration_ms=1,
            )
        return RunnerResult(output={"edges": []}, runner=self.name, duration_ms=1)

    monkeypatch.setattr("cogvault.runners.claude_cli.ClaudeCliRunner.invoke", fake_invoke)

    # batch_size=1 -> 6 separate extraction calls.
    start = time.perf_counter()
    extract_entities_for_vault("v1", batch_size=1)
    elapsed = time.perf_counter() - start
    # Sequential would be 6 * 0.15 = 0.9s. Concurrency must beat that clearly.
    assert elapsed < 0.6, f"extraction not concurrent: {elapsed:.2f}s"


def test_no_quadratic_entity_listing(tmp_path, monkeypatch):
    """The existing-entity snapshot must be read a small constant number of
    times, not once per extracted entity (the old O(N^2) hot path)."""
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    vd = vault_dir("v1")
    (vd / ".cogvault").mkdir(parents=True, exist_ok=True)
    repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
    repo.init()
    # 8 chunks, each yielding entities via ScriptRunner regex.
    _seed(repo, [f"Person One{i} joined ORGX{i} in 2020." for i in range(8)])

    calls = {"list_entities": 0, "list_edges": 0}
    real_list_entities = VaultRepo.list_entities
    real_list_edges = VaultRepo.list_edges

    def counting_list_entities(self):
        calls["list_entities"] += 1
        return real_list_entities(self)

    def counting_list_edges(self):
        calls["list_edges"] += 1
        return real_list_edges(self)

    monkeypatch.setattr(VaultRepo, "list_entities", counting_list_entities)
    monkeypatch.setattr(VaultRepo, "list_edges", counting_list_edges)

    extract_entities_for_vault("v1", script_only=True, batch_size=4)

    # Old code: O(entities) list_entities + O(edges) list_edges. New code loads
    # each snapshot a small constant number of times.
    assert calls["list_entities"] <= 3, calls
    assert calls["list_edges"] <= 3, calls


def test_resolve_workers_honors_env(monkeypatch):
    monkeypatch.setenv("COGVAULT_LANE2_WORKERS", "5")
    assert _resolve_workers(0) == 5
    # Explicit positive arg always wins over the env default.
    assert _resolve_workers(2) == 2


def test_resolve_workers_default_is_bounded(monkeypatch):
    monkeypatch.delenv("COGVAULT_LANE2_WORKERS", raising=False)
    w = _resolve_workers(0)
    assert 1 <= w <= 8
