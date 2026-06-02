# Usage

A task-oriented, end-to-end walkthrough of running cogvault. For the
flag-by-flag reference see [commands.md](commands.md); for installation see
[install.md](install.md); when something breaks see
[troubleshooting.md](troubleshooting.md).

Throughout, `cogvault` means the CLI on your `PATH`. If you installed into a
virtualenv, either activate it (`.venv\Scripts\Activate.ps1` on Windows,
`source .venv/bin/activate` elsewhere) or call the full path
(`.venv\Scripts\cogvault.exe`).

---

## The mental model

cogvault turns a pile of files into a **queryable, cited second brain** that
never leaves your machine. Ingestion runs two lanes over every file:

- **Lane 1 — retrievable:** parse → chunk → embed → full-text (FTS5/BM25) +
  vector (LanceDB) indexes.
- **Lane 2 — connected:** classify → extract entities → normalize → infer
  edges → build a SQLite knowledge graph.

You then **ask questions** and get answers with inline citations pointing at the
exact source chunks, plus a verifier that checks the cited text actually
supports each claim.

Three local stores per vault — SQLite (`sources`, `chunks`, `entities`,
`edges`, `jobs`), a LanceDB vector index, and a plain-markdown
tree — all under the **brain home**. Nothing is uploaded anywhere.

### Where your data lives

`cogvault init` creates a central **brain home** — an OS-standard data
directory, **independent of your current folder**:

| OS | Brain home |
|---|---|
| Windows | `%LOCALAPPDATA%\cogvault` |
| macOS | `~/Library/Application Support/cogvault` |
| Linux | `$XDG_DATA_HOME/cogvault` (default `~/.local/share/cogvault`) |

Vaults live under it at `…/cogvault/vaults/<name>/`. Override the location with
`--home PATH` or the `COGVAULT_HOME` environment variable (handy for keeping a
brain inside a project folder, or for fully isolated sandboxes). Your **source
files are never moved or modified** — cogvault only reads them and stores its
indexes inside the vault.

---

## Quickstart (60 seconds)

```bash
cogvault init                                       # set up the brain home + ~/.claude artifacts
cogvault vault create demo                          # create a vault
cogvault ingest examples/sample-vault --vault demo  # parse → chunk → embed → extract → graph
cogvault answer "who works on the Atlas Migration?" --vault demo
cogvault dashboard                                  # explore it at http://127.0.0.1:7321
```

Expected: a short, cited answer naming Jane Rivera and Sam Okafor, each footnote
pointing at the markdown file + line range it came from.

---

## 1. Set up (once)

```bash
cogvault init
cogvault doctor      # confirm the environment is healthy
```

`init` creates the brain home (with `vaults/`, `jobs/`, `logs/`, `cache/`, a
default `config.toml`, and an empty `registry.json`) and writes the Claude Code
artifacts into `~/.claude/` (6 agents, 25 skills, 13 commands). Pass
`--no-claude-files` to skip the Claude Code parts. `init` does **not** create a
vault.

`doctor` runs health checks (environment, disk, schema/index/graph integrity,
artifacts). A ⚠ on **Runners** ("no claude/codex CLI") is normal — see
[Runners](#runners-script-vs-claudecodex) below.

## 2. Create a vault

A *vault* is one isolated brain — its own documents, index, and graph. Keep
separate domains in separate vaults (e.g. `work`, `research`, `personal`).

```bash
cogvault vault create work
cogvault vault list
```

## 3. Ingest your files

Point cogvault at a file or a directory; it walks the tree and processes every
supported file.

```bash
cogvault ingest C:\path\to\docs --vault work
```

**Supported formats:** Markdown, plain text, PDF (`pypdf`), DOCX
(`python-docx`), source code (tree-sitter, analyzed statically — **never
executed**), plus CSV/JSON as text. The heavy parsers come from the
`[ingest]` install extra.

Ingestion prints one JSON summary line:

```json
{"job_id":"ingest-…","ingested":26,"skipped":0,"failed":[],"entities_added":208,"edges_added":417,"graph":{"node_count":208,"edge_count":417}}
```

It auto-chains entity extraction → kind-normalization → graph build, so after a
successful ingest the vault is immediately queryable **and** connected.

- **Large jobs:** add `--detach` to run in the background and get a `job_id`
  back instantly. Track it with `cogvault jobs list` / `cogvault jobs show <id>`.
- **Re-ingesting** the same files is safe — unchanged files are skipped by
  content hash.
- **Relative paths** are stored as you pass them (so ingesting from a stable
  working directory keeps the source column tidy in the dashboard).

## 4. Ask questions

Two surfaces, same retrieval engine:

```bash
# Cited answer (machine-readable JSON: answer, citations, runner, verified)
cogvault answer "what's our security posture?" --vault work

# Inspect the raw retrieved chunks behind an answer
cogvault query "security posture" --vault work --mode hybrid --k 10
```

**`answer`** generates a prose answer with inline citations (`[^work:42]`) and
runs the citation verifier (`verified.fraction_unsupported` — lower is better).

**`query`** returns the ranked chunks only, so you can see *what* would be fed to
the answerer. Modes:

| `--mode` | Retrieval |
|---|---|
| `hybrid` (default) | vector + full-text, fused |
| `fts` | full-text / BM25 only |
| `vector` | embeddings only |
| `graph` | walk the knowledge graph from entities mentioned in the question |

Tip: use `answer --script-only` (and `query --mode fts`) for a fast, fully
offline path that skips the embedder.

## 5. Explore visually

```bash
cogvault dashboard            # http://127.0.0.1:7321, auto-refresh every 3s
```

A read-only cockpit: live vault stats, job progress, a per-vault **entity
browser** (filter by kind, search, click through to evidence), a **knowledge
graph** canvas (Cytoscape.js), a **query runner**, and doctor health.

- It binds to `127.0.0.1` only — nothing is exposed to your network.
- **All mutations go through the CLI / slash commands, never the UI.**
- **Leave the terminal window open** while you browse; closing it (Ctrl-C)
  stops the server. Bind elsewhere with `--port` / `--host` (a non-loopback
  host requires a bearer token).

See the [dashboard screenshots](../README.md#dashboard) in the README.

---

## Maintaining a vault

As your sources change, keep the brain in sync:

```bash
# Soft-delete a source (bi-temporal — nothing is destructively dropped)
cogvault forget <path-as-stored> --vault work

# Find + apply duplicate-entity merges
cogvault dedupe --vault work                 # propose only (prints JSON)
cogvault dedupe --vault work --auto          # apply merges scoring ≥ 0.85
cogvault dedupe --vault work --auto --min-score 0.9 --kind person

# Rebuild indexes after manual changes
cogvault reindex --vault work --scope all    # fts → entities → graph → vectors
cogvault reindex --vault work --scope graph  # or a single scope: fts|vectors|graph|entities
```

Notes:

- **`forget`** matches the path in its **stored form**. On Windows that means
  backslashes — if a forward-slash path reports `source not found`, use the
  exact string shown by the dashboard / `query` results.
- **`reindex --scope vectors`** re-embeds all chunks and may download the
  embedding model on first use. Stay offline with `--no-download` or
  `COGVAULT_NO_NETWORK=1` (it just drops the vector index in that case).
- **Jobs:** `cogvault jobs list`, `cogvault jobs show <id>`,
  `cogvault jobs cancel <id>`.

## Working with multiple vaults

```bash
cogvault vault link work research        # register a relationship in the registry
cogvault vault export work --out C:\backup\work   # copy a whole vault out
cogvault vault delete old                # remove from registry (keeps files)
cogvault vault delete old --purge        # also rm -rf the vault directory
```

Linked vaults enable cross-vault questions from a Claude Code session (below).

---

## The Claude Code experience

`cogvault init` installs managed slash commands and agents into `~/.claude/`, so
you can drive the brain conversationally from a `claude` session. Each command
wraps the CLI above:

| Slash command | Does | CLI it wraps |
|---|---|---|
| `/cogvault:init <vault>` | create a vault | `vault create` |
| `/cogvault:ingest <path>` | ingest a path (detaches for big jobs) | `ingest` |
| `/cogvault:ask <question>` | cited Q&A | `answer` |
| `/cogvault:status` | vault stats + running jobs | `doctor` + stats |
| `/cogvault:vaults` | list vaults + link graph | `vault list` |
| `/cogvault:graph <vault>` | rebuild the graph snapshot | `build-graph` |
| `/cogvault:reindex <vault>` | rebuild indexes | `reindex` |
| `/cogvault:forget <path>` | soft-delete a source | `forget` |
| `/cogvault:dedupe <vault>` | propose + apply merges | `dedupe` |
| `/cogvault:link <a> <b>` | link two vaults | `vault link` |
| `/cogvault:export <vault>` | copy a vault out | `vault export` |
| `/cogvault:doctor` | health checks | `doctor` |
| `/cogvault:help` | list all slash commands | — |

A `master-second-brain` orchestrator plus five sub-agents (`librarian`,
`cartographer`, `oracle`, `curator`, `scout`) compose these into cross-vault
workflows with grounded, cited answers — e.g. *"what do we know about Acme's
security posture across all vaults?"*

Run `/cogvault:help` in a session for the live list, or `cogvault --help` for
the complete CLI surface.

---

## Runners: script vs claude/codex

cogvault never calls a cloud LLM API. The AI steps (classification, entity
extraction, edge inference, answering, dedupe proposals) are delegated to an AI
**CLI you already run**, with a deterministic fallback:

1. **`claude`** (Claude Code) — preferred, highest quality.
2. **`codex`** — fallback.
3. **script runner** — a deterministic, fully-offline analyzer used when no AI
   CLI is available.

With the script runner everything still works end-to-end, but extraction is
**simpler**: fewer entities, looser entity *kinds*, and `co-occurs` edges
instead of typed relationships (`works-at`, `uses`, …). If `cogvault doctor`
reports *"no claude/codex CLI"* you're on the script runner — install
[Claude Code](https://claude.com/claude-code) or Codex on your `PATH` for
LLM-quality structure.

Tune the LLM path with `COGVAULT_STRUCTURED_RUNNER_MODEL` (default `haiku`) and
Lane-2 concurrency with `COGVAULT_LANE2_WORKERS`.

---

## Configuration knobs

| Env var | Purpose | Default |
|---|---|---|
| `COGVAULT_HOME` | Brain-home data directory | platform data dir |
| `COGVAULT_LANE2_WORKERS` | Lane-2 (entity/graph) concurrency | `min(8, cpu_count)` |
| `COGVAULT_STRUCTURED_RUNNER_MODEL` | Model for structured-output personas | `haiku` |
| `COGVAULT_NO_NETWORK` | Disable model/asset downloads | unset |
| `CLAUDE_HOME` | Where `init` writes Claude Code artifacts | Claude Code default |

Global defaults live in `<brain home>/config.toml`; per-vault overrides go in
`<brain home>/vaults/<name>/.cogvault/vault.toml`.

---

## A complete loop

```bash
cogvault init
cogvault vault create work
cogvault ingest ~/notes --vault work          # parse → index → extract → graph
cogvault answer "what did we decide about X?" --vault work
cogvault dashboard                            # browse entities + graph

# …time passes, sources change…
cogvault ingest ~/notes --vault work          # picks up new/changed files
cogvault forget ~/notes/old.md --vault work   # retire a source
cogvault dedupe --vault work --auto           # tidy duplicate entities
cogvault reindex --vault work --scope graph   # refresh the graph snapshot
```

Your vault is plain, portable markdown plus local SQLite + LanceDB
files you own — no lock-in, no telemetry. Back it up by copying the vault
directory (or `cogvault vault export`).

### Where next

- [commands.md](commands.md) — every command and flag.
- [install.md](install.md) — install paths and platform notes.
- [troubleshooting.md](troubleshooting.md) — common errors and fixes.
