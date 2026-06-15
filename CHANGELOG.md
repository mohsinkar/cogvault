# Changelog

All notable changes to **cogvault** are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.3.0] — 2026-05-28

First public open-source release.

cogvault was extracted from an internal monorepo tool (previously named
`kc-brain`) and rebranded end-to-end for a standalone launch. The engine is
unchanged — the runner-pool contract, the staged parallel Lane-2 pipeline, the
bi-temporal SQLite model, and the full test suite all carry over intact
(401 passed, 8 skipped).

### Changed
- **Renamed** the package, CLIs, environment variables, and Claude Code surface
  from `kc-brain` → `cogvault`:
  - dist/import package `kc_brain` → `cogvault`; CLIs `kc-brain` → `cogvault`,
    `kc-brainctl` → `cogvaultctl`.
  - env vars `KC_BRAIN_*` → `COGVAULT_*` (`COGVAULT_HOME`, `COGVAULT_LANE2_WORKERS`,
    `COGVAULT_STRUCTURED_RUNNER_MODEL`, `COGVAULT_NO_NETWORK`, `COGVAULT_PERF`).
  - per-vault data dir `.kc/` → `.cogvault/`; Claude Code slash prefix
    `/brain:*` → `/cogvault:*`; managed-artifact dirs `skills/kc-brain` →
    `skills/cogvault`, `commands/brain` → `commands/cogvault`.
- Added OSS project metadata (authors, keywords, classifiers, URLs), ruff
  configuration, and a `[ingest]`/`[dev]` extras split.

### Performance & correctness (carried over from the 0.3.0 engine sweep)
- **Parallel Lane 2:** entity extraction → graph build now runs as a staged,
  parallel pipeline (`ThreadPoolExecutor`), batched extraction carrying
  `chunk_indices` provenance and per-chunk edge inference preserving
  `evidence_chunk_id`. Tunable via `COGVAULT_LANE2_WORKERS`.
- **Import-time schema caching** for persona JSON schemas, plus a new `doctor`
  **graph-staleness** check.
- **Kind-normalization** pass for extracted entity kinds.

### Added (engine lineage, prior internal releases)
- Knowledge graph: 5-kind entity extraction, typed edges, bi-temporal
  (`valid_from`/`valid_to`) SQLite model, per-vault graph builder, graph-aware
  retrieval, and a `/graph` dashboard canvas (Cytoscape.js).
- Embeddings + retrieval + chat: LanceDB vectors, SQLite FTS5 (BM25), hybrid
  retrieval with a query planner, streamed cited answers, and a citation
  verifier.
- Dashboard: dark cockpit UI with vault/job/doctor views, entity browser, and
  query runner.
- Claude Code surface: `master-second-brain` orchestrator + 5 sub-agents,
  25 skills, 13 `/cogvault:*` slash commands, written into `~/.claude` by
  `cogvault init`.
- Foundation: staged ingestion pipeline, document parsing (PDF/DOCX/markdown/
  code), runner pool (`claude` > `codex` > deterministic script runner) with
  availability checks, timeouts, retries, and structured-output mode.

[Unreleased]: https://github.com/mohsinkar/cogvault/compare/v0.3.0...HEAD
[0.3.0]: https://github.com/mohsinkar/cogvault/releases/tag/v0.3.0
