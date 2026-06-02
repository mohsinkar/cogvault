# cogvault v0.3.0 -- acceptance log

**Date:** 2026-05-28
**Branch:** `feat/cogvault` (built on `5447b3b`, v0.2.1)
**Test suite:** 401 passed, 8 skipped (+14 new vs v0.2.1's 387)

v0.3.0 is a perf + correctness sweep with three changes:

1. **Lane 2 throughput rewrite (#5o).** `extract_entities_for_vault` went from a
   sequential per-chunk loop -- which also re-listed *all* entities and *all*
   edges once **per row** (O(N²) DB scans, the dominant cost of the ~3-hour
   real-codebase ingest) -- to a four-stage pipeline:
   1. parallel **batched** entity extraction via `ThreadPoolExecutor`
      (`batch_size` chunks per LLM call; each entity maps back to its source
      chunk(s) via the response's `chunk_indices`);
   2. serial SQLite upsert (existing-entity set loaded **once**) + chunk→member
      map;
   3. parallel per-chunk edge inference (`evidence_chunk_id` preserved);
   4. serial edge insert (existing-edge set loaded **once**).
   All SQLite access stays on the calling thread; only GIL-releasing subprocess
   LLM calls run on the executor. Concurrency is `COGVAULT_LANE2_WORKERS` (default
   `min(8, cpu_count)`). Haiku remains the structured-runner default
   (`COGVAULT_STRUCTURED_RUNNER_MODEL`, defaults to `haiku`). The detached job path
   (`cogvaultctl`) was also flipped from `script_only=True` → the full
   RunnerPool, matching the foreground path.
2. **Schema caching (#5p).** JSON schemas are read once at module import into
   `personas.SCHEMAS`; `load_schema` serves from memory, so an in-flight job is
   immune to a package reinstall wiping the schemas dir. `doctor`'s **Graph
   freshness** check now also flags the "graph.json missing while entities
   exist" signature (a structure chain that extracted entities but skipped
   build_graph).
3. **Kind normalization (#5n).** New `normalize-kinds` command +
   `normalize_kinds_for_vault`, chained post-ingest before the graph snapshot.
   Reconciles entities whose normalized canonical (lowercased,
   punctuation/whitespace-collapsed) collides across kinds, folding minorities
   into the majority kind (deterministic alphabetical tiebreak; merges exact
   duplicates so edges are preserved). Fuzzy cross-spelling reconciliation
   ("Postgres" vs "PostgreSQL") remains a dedupe concern.

---

## What was verified here (automated)

- **Full suite:** `401 passed, 8 skipped`. New tests:
  `test_schema_cache.py`, `test_doctor_graph_missing.py`,
  `test_kind_normalization.py`, `test_lane2_parallel.py` (batched-extraction
  chunk-provenance, real concurrency via wall-clock assertion, absence of the
  O(N²) listing, worker resolution).
- **Gated perf** (`COGVAULT_PERF=1`): doctor <2s, init <500ms, graph-build-1k
  <500ms, FTS-10k <200ms, cold-hybrid <800ms -- all PASS.
- **Independent code review** of the concurrency rewrite: no material issues
  (thread-safety, provenance, counting, cancellation all confirmed).
- **Live end-to-end pipeline smoke (ScriptRunner path):** 5 entity-rich
  fixtures → chunks persisted → new staged Lane 2 ran → 79 entities, 206 edges,
  `graph.json` written, normalization ran, no crash. This proves the new
  pipeline / executor / DB-serialization / graph-build wiring works on real
  data. (The `claude` LLM path could **not** be exercised from this controller
  -- see below.)

## AC status (Spec Section 23)

| AC | Status | Note |
|----|--------|------|
| AC1 install+init <60s fresh machine | **DEFERRED (manual)** | `init` <500ms is test-backed; network `pipx install` needs a clean box. |
| AC2 200-PDF detached ingest <5min | **DEFERRED (manual)** | Needs real PDFs + the `[ingest]` extra (`fastembed`) + live `claude` for the perf the rewrite targets. |
| AC3 cross-vault cited answer <6s | **DEFERRED (manual)** | Interactive `master-second-brain` session; controller can't drive it. |
| AC6 vault readable in a markdown editor | **DEFERRED (manual)** | Directory structure test-backed; visual render needs a markdown editor. |

### Why the live-Claude path is still deferred

The controller shell (git-bash + repo `.venv`) cannot invoke the locally
installed `claude` — it's an npm `.cmd` shim and `available()`'s
`subprocess.run(["claude","--version"])` resolves to `binary-not-found` without
the explicit extension. This is the **same "can't drive live Claude from this
controller" limitation the v0.1.0 acceptance log recorded**, not a code
regression: the runner is unchanged from the v0.2.1 that the user's real 3-hour
codebase ingest (282 high-quality entities) and the v0.1.4 live smoke (89
entities) both exercised successfully. The Lane 2 rewrite is validated against
a mocked `claude` (unit tests) and a live `ScriptRunner` (smoke above); the
live-LLM Lane 2 run must happen on the user's machine.

> Observation (pre-existing, out of scope): on Windows where `claude` is only an
> npm `.cmd`/`.ps1` shim, `ClaudeCliRunner` resolving `bin_path="claude"` via
> bare `subprocess.run` may not find it. If a future fresh-machine smoke shows
> the runner falling back to ScriptRunner (person/org/date kinds + `co-occurs`
> edges are the tell), set `bin_path`/PATH so `claude.cmd` resolves, or run
> cogvault from the same shell context where the console script finds `claude`.

## Turnkey manual smoke (run on the target machine, where `claude` resolves)

```bash
# 0. fresh install (AC1) -- time it
pipx install --force "dist/cogvault-0.3.0-py3-none-any.whl[ingest]"   # or: pipx install cogvault[ingest]
time cogvault init

# 1. live Lane 2 (the v0.3.0 headline) -- confirm LLM-quality kinds, time it
cogvault vault create accept
time cogvault ingest <folder-of-docs> --vault accept
cogvault doctor                          # expect all-green (or Runners=warn if no CLI)
#   PASS if entity kinds include technology/system/project (not just person/org/date)
#   and edges are typed (works-at/uses/...), NOT 'co-occurs' (that = ScriptRunner fallback).
#   Tune throughput with: COGVAULT_LANE2_WORKERS=8 COGVAULT_STRUCTURED_RUNNER_MODEL=haiku

# 2. AC2 -- 200-PDF detached wall-clock
time cogvault ingest <200-pdf-folder> --vault bulk --detach
cogvault jobs list                       # watch to completion; assert <5min, session not held

# 3. AC3 -- cross-vault, inside a `claude` session
#    > what do we know about <X> across all vaults?   (expect grounded citations, <6s)

# 4. AC6 -- open ~/.cogvault/vaults/accept/notes/ in a markdown editor; check wiki-links/backlinks resolve
```

## Verdict

Engineering for v0.3.0 is complete and fully test-backed (401 green + gated
perf + review). The four real-machine acceptance items remain **DEFERRED to a
manual smoke on the target machine** — unchanged in nature from prior releases,
and now with the additional live-LLM Lane 2 throughput check folded in. Gate
these before any `twine upload`.
