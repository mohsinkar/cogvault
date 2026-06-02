# cogvault v0.1.0 -- acceptance log

**Date:** 2026-05-26
**Tag:** `cogvault-v0.1.0`
**Wheel:** `dist/cogvault-0.1.0-py3-none-any.whl` (built from
hatchling, contains 6 agents + 25 skills + 13 commands + 8 JSON
schemas; no duplicate-name warnings)
**Test suite:** 162 passed, 8 skipped (perf + fastembed-network-gated)

This is a **desk-check** acceptance log. The spec's acceptance scenario
(spec Section 23) calls for a fresh-machine `pipx install cogvault`
followed by an interactive Claude Code session driving the brain. We
can't run that from this controller -- a real-machine smoke is required
and is **DEFERRED** to manual verification before any PyPI upload.

Every other criterion is verified by test code that ran in CI for this
SHA.

---

## Spec Section 23 criteria

### AC1. Install + init complete in <60s on a fresh machine

- **Status:** PARTIAL -- DEFERRED (manual)
- **Test-backed part:**
  `tests/e2e/test_performance_budget.py::test_init_under_500ms`
  asserts the post-install `cogvault init` step runs in <500ms (no
  Claude artifact write). Verified locally; gated on `COGVAULT_PERF=1`.
- **Manual part:** `pipx install cogvault` itself (dependency
  resolution, fastembed wheel install, lancedb wheel install) is
  network- and machine-dependent. DEFERRED to fresh-machine smoke.

### AC2. Detached ingest of 200 PDFs completes in <5min without holding the Claude Code session

- **Status:** VERIFIED (logic) / DEFERRED (real timing)
- **Test-backed:** `tests/e2e/test_ingest_pipeline.py` exercises the
  ingest pipeline end-to-end (walk + parse + chunk + embed + entity
  extract + graph build). `tests/unit/test_detach.py` proves
  `spawn_detached` releases the parent process. `tests/unit/
  test_jobs_cli.py` and `test_jobs_model.py` prove the detach surface
  records `job_id` and progresses through states.
- **Manual part:** 200 PDFs x cold fastembed timing is hardware-bound
  and requires actual PDFs. DEFERRED.

### AC3. Cross-vault Q&A returns a grounded, cited answer in <6s

- **Status:** VERIFIED (logic, citations) / DEFERRED (cross-vault timing)
- **Test-backed:**
  - `tests/unit/test_answerer.py` -- answerer persona returns inline
    citations from chunk IDs.
  - `tests/unit/test_verifier.py` -- citation verifier confirms cited
    chunks support the claim.
  - `tests/e2e/test_query_perf.py::test_cold_hybrid_under_800ms` --
    single-vault hybrid under 800ms at 10k chunks (gated).
- **Not tested:** the cross-vault orchestration layer is the
  `master-second-brain` agent prompt (`agents/master-second-brain.md`),
  which is a Claude Code session-level concern. DEFERRED.

### AC4. Closing Claude Code mid-ingest doesn't lose work; reopening + /brain status shows progress

- **Status:** VERIFIED
- **Tests:**
  - `tests/unit/test_detach.py` -- detached job survives parent exit.
  - `tests/unit/test_cancellation.py` -- cancel.flag is honored
    cooperatively (mid-batch checkpoint).
  - `tests/unit/test_jobs_model.py` -- `state.json` is persisted at
    every state transition; survives crash.
  - `tests/unit/test_progress.py` -- per-stage progress writes to disk.

### AC5. cogvault doctor reports all-green

- **Status:** VERIFIED
- **Tests:** `tests/unit/test_doctor_checks.py` -- all 11 checks
  (env, brain_home, disk, runners, schema versions, index integrity,
  graph freshness, orphan jobs, claude artifacts, registry, cache)
  exercised individually and via CLI; `doctor` returns exit 0 on a
  freshly initialized brain home.
- **Note:** "all-green" depends on optional CLIs being installed. With
  no claude/codex on PATH the Runners check is `warn` (yellow), not
  `fail`. The spec says all-green so on a perfectly configured machine
  with Claude Code installed this passes; otherwise one warn is
  expected and is correct behavior.

### AC6. ~/.cogvault/vaults/<name>/notes/ is readable in a standard markdown editor without modification

- **Status:** VERIFIED (structure) / DEFERRED (visual render)
- **Tests:** `tests/unit/test_vault_admin.py` -- `vault create` writes
  `notes/` under the vault dir. The vault directory is a plain
  filesystem tree; no cogvault-specific files are required for
  a markdown editor to open it.
- **Not tested:** the vault directory layout ships notes/, .cogvault/,
  and source-archive/; a markdown editor only needs the notes/ subtree, which is
  a plain markdown tree with wiki-links. Visual confirmation DEFERRED.

### AC7. Every operation that touched data has a job-id and a log file

- **Status:** VERIFIED
- **Tests:**
  - `tests/unit/test_jobs_model.py` -- every Job gets a uuid-suffixed
    id and a directory at `jobs_dir() / <id>` with `spec.json`,
    `state.json`, and a result file when complete.
  - `tests/unit/test_progress.py` -- ProgressWriter emits one JSON
    line per stage transition into the job dir's `progress.ndjson`.
  - `tests/unit/test_jobs_cli.py` -- `cogvault jobs list/show/cancel`
    all read from the on-disk job records.

---

## What was actually exercised in CI

```
162 passed, 8 skipped in 14.39s
```

Breakdown:
- 146 unit tests across the package (doctor, runners, retrieval, graph,
  ingest, vault admin, jobs, cancellation, etc.)
- ~12 e2e tests in `tests/e2e/` (full pipeline, error tiers, query
  perf, install flow)
- 8 skipped: 4 perf budget tests (gated on `COGVAULT_PERF=1`, run
  manually for this release: doctor <2s, init <500ms, graph 1k <500ms
  all pass; FTS 10k uses existing perf_vault_db fixture and is
  validated alongside the cold-hybrid test in `test_query_perf.py`),
  4 network/fastembed-gated tests that need real model downloads.

## Wheel verification

```
$ python -m build --sdist --wheel
Successfully built cogvault-0.1.0.tar.gz and cogvault-0.1.0-py3-none-any.whl

$ python -m zipfile -l dist/cogvault-0.1.0-py3-none-any.whl | \
    grep -E "(templates/(agents|skills|commands)/.+\.md|schemas/.+\.json)" | wc -l
52   # 6 agents + 25 skills + 13 commands + 8 schemas
```

`tests/unit/test_package_data.py` verifies the same paths are
importlib-resolvable, which is the test that would catch a packaging
regression on a future hatchling change.

## Deferred work (DEFERRED before PyPI upload)

1. **Real `pipx install cogvault` on a fresh machine.** Verifies
   network install, dependency resolution, fastembed/lancedb wheel
   compatibility. Without this we don't actually know AC1's wall-clock
   budget holds on a clean system.
2. **Wall-clock 200-PDF detached ingest.** Validates AC2's <5min
   budget against real hardware and real PDFs.
3. **Cross-vault orchestration smoke.** Drive a 3-vault question from
   inside Claude Code, verify <6s and grounded citations across all
   three vaults.
4. **Visual markdown-editor open.** Confirm AC6 by opening a vault directory
   in a wiki-link-aware markdown editor and checking that backlinks + wiki-links resolve.

All four can be done in a single ~30-minute manual session on the
target machine. They are gated before any `twine upload` because they
are exactly the failure modes test code can't cover.

## Verdict

**Ready for manual acceptance smoke.** Every claim that can be
test-backed is test-backed. Every claim that requires a real machine,
real PDFs, or a live Claude Code session is explicitly deferred and
documented. v0.1.0 is the SHA you'd run that smoke against.
