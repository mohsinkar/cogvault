# Contributing to cogvault

> A second brain that never leaves your machine.

Thanks for your interest in improving **cogvault**. This guide covers local
setup, the test and lint workflow, the non-negotiable local-first guardrails,
and how to extend the system with new runners and personas.

cogvault is a local-first, Claude-Code-native second brain: it parses, chunks,
embeds, and extracts entities from your documents, code, and notes, building a
plain-markdown vault, a SQLite knowledge graph, and a local vector
index — then answers questions with inline, verified citations. All AI work is
delegated to your locally installed `claude` / `codex` CLIs, with a deterministic
script runner as fallback. cogvault never calls cloud LLM APIs and never executes
the code you ingest.

- Repo: https://github.com/mohsinkar/cogvault
- License: MIT
- Python: 3.11 and 3.12

---

## Dev setup

```bash
git clone https://github.com/mohsinkar/cogvault
cd cogvault

py -3.11 -m venv .venv
# Windows:  .venv\Scripts\activate
# POSIX:    source .venv/bin/activate

py -3.11 -m pip install -e ".[dev,ingest]"
```

The `[ingest]` extra pulls in the heavy parsers and embeddings stack
(`pypdf`, `python-docx`, `tree-sitter`, `fastembed`, `lancedb`, `pyarrow`).
The test suite imports `lancedb` and `fastembed`, so you must install both
`dev` and `ingest` extras to run it.

---

## Running tests

```bash
pytest
```

Expected baseline: **401 passed, 8 skipped**.

Performance tests are gated and off by default. Enable them explicitly:

```bash
COGVAULT_PERF=1 pytest
```

Network / embedder end-to-end tests are similarly gated behind `COGVAULT_E2E=1`.
Leave both unset for normal local runs and in CI.

Useful environment variables when developing:

| Variable | Purpose |
| --- | --- |
| `COGVAULT_HOME` | Override the data directory |
| `COGVAULT_LANE2_WORKERS` | Entity-extraction (Lane 2) concurrency |
| `COGVAULT_STRUCTURED_RUNNER_MODEL` | Structured-output model (default `haiku`) |
| `COGVAULT_NO_NETWORK` | Disable downloads |
| `COGVAULT_PERF` | Enable gated performance tests |
| `COGVAULT_E2E` | Enable network / embedder e2e tests |

(`CLAUDE_HOME` is Claude Code's own variable — leave it as-is.)

---

## Lint & format

We use [ruff](https://docs.astral.sh/ruff/) for both linting and formatting.
CI runs these in check mode, so run them before pushing:

```bash
ruff check .
ruff format --check .
```

To auto-fix:

```bash
ruff check --fix .
ruff format .
```

---

## Test-driven development

cogvault is developed test-first. The expectation for any feature or bugfix:

1. **Write a failing test** that captures the desired behavior.
2. Run it and confirm it fails for the right reason.
3. Write the minimum implementation to make it pass.
4. Refactor with the test as your safety net.

PRs that add behavior without accompanying tests will be asked to add them.

---

## Local-first guardrails (non-negotiable)

These are core to what cogvault is. PRs that violate them will not be merged.

- **No cloud LLM calls, ever.** All AI work goes through the local runner pool
  (`claude` > `codex` > `script`). Do not add direct calls to hosted LLM APIs,
  SDKs, or remote inference endpoints.
- **Never execute ingested code.** Repositories and source files are treated as
  data. Use static analysis only — no importing, no `exec`, no subprocessing of
  user-supplied code.
- **Keep data on the machine.** Embeddings, the SQLite graph, and the markdown
  vault are all local. Respect `COGVAULT_NO_NETWORK` and avoid introducing
  silent network dependencies.

---

## Extending cogvault

cogvault's intelligence is **data-driven**. Prefer adding configuration over
adding code paths.

### Add a persona

Personas (e.g. `classifier`, `entity_extractor`, `edge_inferrer`, `answerer`,
`dedup_proposer`) are declarative entries — a **prompt** plus a **JSON schema**
describing the structured output the engine expects back. To add one:

1. Define the persona as a prompt + JSON-schema entry alongside the existing
   personas. Do not hardcode a new Python class per persona.
2. Specify the structured-output schema the runner must satisfy.
3. Add a test that exercises the persona against a fixture (script runner is
   ideal for deterministic tests).

Persona output flows through the same bi-temporal SQLite model
(`valid_from` / `valid_to`) with provenance recorded via `evidence_chunk_id`,
so new facts and edges remain traceable to their source chunk.

### Add a runner

Runners adapt an AI backend to the engine. The pool resolves them in priority
order `claude` > `codex` > `script`, falling back when one is unavailable. A new
runner must implement the full contract:

- **availability** — detect whether the backend can be used right now
- **timeout** — bound every invocation
- **retry** — retry transient failures
- **structured-output** — return JSON that validates against the persona schema
- **fallback** — degrade cleanly so the pool can move to the next runner

Heavy work (entity extraction) runs in parallel via Lane 2
(`ThreadPoolExecutor`, tunable with `COGVAULT_LANE2_WORKERS`); make sure new
runners are safe to invoke concurrently.

---

## PR checklist

Before opening a pull request:

- [ ] `pytest` passes (401 passed, 8 skipped baseline)
- [ ] `ruff check .` and `ruff format --check .` are clean
- [ ] New behavior is covered by a test (written test-first)
- [ ] No cloud LLM calls or network dependencies introduced
- [ ] No execution of ingested code (static analysis only)
- [ ] New personas/runners are data-driven and documented
- [ ] Commit messages follow Conventional Commits

### Conventional Commits

Use [Conventional Commits](https://www.conventionalcommits.org/) for messages,
e.g. `feat: add edge_inferrer persona`, `fix: bound runner timeout`,
`test: cover dedup_proposer schema`, `docs: clarify install extras`.

---

## Security

Please report vulnerabilities privately via GitHub
[Security Advisories](https://github.com/mohsinkar/cogvault/security/advisories/new)
— **do not** open a public GitHub Issue or post exploit details publicly until a
fix is available. See [SECURITY.md](SECURITY.md) for the full reporting process
and response expectations; it is the single source of truth for security reports.
