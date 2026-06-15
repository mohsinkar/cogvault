<div align="center">

<img src="assets/logo.svg" alt="cogvault" height="96" onerror="this.style.display='none'" />

# cogvault

**A second brain that never leaves your machine.**

Local-first, Claude-Code-native knowledge engine. Point it at your scattered
PDFs, repos, exports, and notes — cogvault parses, chunks, embeds, and extracts
the entities and relationships inside them, turning a pile of files into a
searchable, connected memory you can actually query.

Ask a question in plain language and get a prose answer with **inline, verified
citations** back to the exact lines that support it — backed by a SQLite
knowledge graph, vector + full-text search, and a read-only dashboard to explore
it all. Every byte stays on your machine; cogvault never calls a cloud LLM API.

**Ingest anything · Ask in plain language · Get cited answers**


[![PyPI](https://img.shields.io/pypi/v/cogvault.svg)](https://pypi.org/project/cogvault/)
[![Python](https://img.shields.io/pypi/pyversions/cogvault.svg)](https://pypi.org/project/cogvault/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![local-first](https://img.shields.io/badge/local--first-no%20cloud-62fa8c.svg)](#privacy--security)

<sub>The PyPI and Python-version badges populate after the first PyPI release; until then, [install from source](#install).</sub>

</div>

---

In **Claude Code** (via the managed `/cogvault:ask` slash command) you get a
polished, cited prose answer:

```console
> /cogvault:ask what's Acme's security posture? --vault work

Acme Robotics standardizes on SOC 2 Type 2 with a quarterly pen-test
cadence [^work:42], and the Atlas Migration adds a zero-trust requirement
for the fleet API [^work:88]. Their lead security engineer is Jane Rivera
[^work:12].

  [^work:12]  people/jane-rivera.md  · L3-9
  [^work:42]  clients/acme-robotics.md · L20-27
  [^work:88]  projects/atlas-migration.md · L5-11
```

The bare `cogvault answer` CLI is the machine-readable surface: it prints a
single-line JSON object (`orjson`) with `answer`, `citations`, `runner`, and
`verified` keys — ideal for scripting or piping into `jq`:

```console
$ cogvault answer "what's Acme's security posture?" --vault work
{"answer":"Acme Robotics standardizes on SOC 2 Type 2 ... [^work:42] ...","citations":["work:42","work:88","work:12"],"runner":"claude","verified":{"fraction_unsupported":0.0}}
```

…and a built-in, read-only **dashboard** to explore your vault visually:

<div align="center">
  <img src="assets/dashboard/01-overview.png" alt="cogvault dashboard — overview with live vault counts, job progress, and doctor health" width="900" />
  <br/>
  <sub>The cockpit overview — vault stats, job progress, and 11 doctor checks at a glance. <a href="#dashboard">More views ↓</a></sub>
</div>

## Why cogvault

Your knowledge is scattered across PDFs, repos, exports, and notes. The
cloud "chat with your docs" tools that promise to fix that **upload everything
you own to someone else's servers** — and then ask you to trust a black box
that can't show its work.

cogvault takes the opposite stance:

- **Local-first, no cloud.** cogvault never calls a cloud LLM API. All AI work
  is delegated to the AI CLIs *you* already run — [Claude Code](https://claude.com/claude-code)
  (`claude`) or Codex (`codex`) — with a deterministic script runner as a
  fallback so it still works fully offline. Every byte stays on your machine.
- **Cited, not hand-wavy.** Answers carry inline citations to the exact chunks
  that support them, and a citation verifier checks the cited text actually
  backs the claim.
- **Yours, in the open.** The vault is plain, portable markdown; the
  graph and index are local SQLite + LanceDB files you own. No lock-in, no
  telemetry.
- **It treats your code as data.** Ingested repos are *never executed* — static
  analysis only.

## Install

cogvault is not on PyPI yet, so install from source. The quickest path is
`pipx` straight from GitHub:

```bash
pipx install "cogvault[ingest] @ git+https://github.com/mohsinkar/cogvault.git"
cogvault init
```

Or clone and install editable (handy for hacking on it):

```bash
git clone https://github.com/mohsinkar/cogvault.git
cd cogvault
pip install -e ".[ingest]"
cogvault init
```

Once the first release lands on PyPI, the slim one-liner
`pipx install "cogvault[ingest]"` will work too.

The `[ingest]` extra pulls the heavy parsers (`pypdf`, `python-docx`,
`tree-sitter`) plus the embedding + vector stack (`fastembed`, `lancedb`,
`pyarrow`) so a fresh machine can ingest PDFs/DOCX and run vector search out
of the box. Dropping the extra (`pip install -e .`) keeps the install slim if
you only need full-text + graph mode.

> **Recommended:** install [Claude Code](https://claude.com/claude-code)
> (`claude`) or Codex (`codex`) on your `PATH`. cogvault uses them for
> high-quality entity extraction, typed-edge inference, classification, and
> answering. Without either, cogvault falls back to a deterministic script
> runner that still works end-to-end — it just extracts fewer entities and
> simpler relationships.

See [docs/install.md](docs/install.md) for platform notes.

## Quickstart (60 seconds)

```bash
cogvault init                                          # set up your brain home + ~/.claude artifacts
cogvault vault create demo                             # create a vault
cogvault ingest examples/sample-vault --vault demo     # parse → chunk → embed → extract → graph
cogvault answer "who works on the Atlas Migration?" --vault demo
```

Expected: a short, cited answer naming Jane Rivera and Sam Okafor, each
footnote pointing at the markdown file + line range it came from. Then explore
it visually:

```bash
cogvault dashboard      # opens http://127.0.0.1:7321
```

For a full, task-oriented walkthrough — ingesting, asking, maintaining, and
running multiple vaults — see the [**usage guide**](docs/usage.md).

## How it works

cogvault runs ingestion as a fixed staged pipeline split into two lanes. **Lane 1**
makes content *retrievable* (parse → chunk → embed → full-text index). **Lane 2**
makes it *connected* (classify → extract entities → normalize → infer typed
edges → build the graph), and runs in parallel across a `ThreadPoolExecutor`.

```mermaid
flowchart TB
    subgraph Ingest["Ingest pipeline (staged, weighted progress)"]
        direction LR
        D[DISCOVERED] --> Q[QUEUED] --> C[CLASSIFYING] --> P[PARSING] --> CH[CHUNKING]
    end

    subgraph L1["Lane 1 · retrievable"]
        direction TB
        EMB[EMBEDDING] --> FTS[(FTS5 / BM25)]
        EMB --> VEC[(LanceDB vectors)]
    end

    subgraph L2["Lane 2 · connected (parallel)"]
        direction TB
        EX[EXTRACTING<br/>entities] --> NM[normalize kinds] --> GR[GRAPHING<br/>typed edges]
    end

    CH --> EMB
    CH --> EX
    GR --> KG[(SQLite knowledge graph<br/>bi-temporal: valid_from/valid_to)]

    subgraph Runners["Runner pool (availability · timeout · retry · structured JSON)"]
        direction LR
        CLA[claude CLI] -->|fallback| COD[codex CLI] -->|fallback| SCR[script runner]
    end

    subgraph Personas["Data-driven personas (prompt + JSON schema)"]
        direction LR
        PA[classifier · entity_extractor · edge_inferrer · answerer · dedup_proposer]
    end

    Runners -.drives.- Personas
    Personas -.power.- C
    Personas -.power.- EX
    Personas -.power.- GR

    subgraph Query["Ask a question"]
        direction TB
        QP[Query planner<br/>vector · graph · SQL · hybrid] --> RET[retrieve chunks]
        RET --> ANS[answerer persona] --> VER[citation verifier]
        VER --> OUT[cited answer]
    end

    VEC --> RET
    FTS --> RET
    KG --> RET
    KG --> VAULT[(plain-markdown<br/>vault)]
```

**Key design points:**

- **Three local stores + a vault.** Per vault: a SQLite database (`sources`,
  `chunks`, `chunks_fts`, `entities`, `edges`, `jobs_meta`), a LanceDB vector
  index, and a plain-markdown tree. Everything lives under
  `.cogvault/` inside the vault directory.
- **Bi-temporal graph.** Entities and edges carry `valid_from` / `valid_to`, so
  soft-deletes and history are first-class — nothing is destructively dropped.
- **Provenance everywhere.** Extracted entities keep `chunk_indices`; every edge
  keeps an `evidence_chunk_id` pointing back at the text that justifies it. That
  chain is what makes citations verifiable.
- **Parallel Lane 2, tunable.** Concurrency is set by `COGVAULT_LANE2_WORKERS`;
  the structured-output model used by personas is set by
  `COGVAULT_STRUCTURED_RUNNER_MODEL` (default `haiku`).

## The Claude Code experience

`cogvault init` writes managed artifacts into `~/.claude` (agents, skills, and
slash commands) so you can drive the brain from a `claude` session:

| Command | Does |
|---|---|
| `/cogvault:init <vault>` | Create a vault |
| `/cogvault:vaults` | List vaults and the link graph |
| `/cogvault:ingest <path>` | Ingest a path (detaches for >200 files) |
| `/cogvault:ask <question>` | Cited Q&A against a vault |
| `/cogvault:status` | Vault stats + running jobs |
| `/cogvault:graph <vault>` | Open the graph snapshot |
| `/cogvault:reindex <vault>` | Rebuild FTS / vectors / graph / entities |
| `/cogvault:forget <path>` | Soft-delete a source |
| `/cogvault:dedupe <vault>` | Propose + apply entity merges |
| `/cogvault:link <a> <b>` | Link two vaults in the registry |
| `/cogvault:export <vault>` | Copy a vault directory out |
| `/cogvault:doctor` | Run the health checks |
| `/cogvault:help` | Index of all skills + commands |

A **`master-second-brain`** orchestrator plus five sub-agents (`librarian`,
`cartographer`, `oracle`, `curator`, `scout`) compose those commands into
conversational, cross-vault workflows:

```text
> what do we know about Acme's security posture across all vaults?

master-second-brain queries each vault, fuses the results, and replies:

  Acme Robotics consistently requires SOC 2 Type 2 and a quarterly
  pen-test cadence [^work:42] [^proposals:17]; the Atlas Migration
  renewal added a zero-trust requirement [^work:88].
```

## Dashboard

```bash
cogvault dashboard      # http://127.0.0.1:7321, auto-refresh every 3s
```

A dark, cockpit-style **read-only** UI: live vault counts, job progress,
a per-vault entity browser (kind filter + search), a query runner
(FTS / vector / hybrid / graph), a Cytoscape.js knowledge-graph canvas with
click-through to evidence, and doctor health at a glance. It binds to
`127.0.0.1` only by default — nothing is exposed to your network unless you
explicitly pass `--allow-remote` — and **all mutations go through the CLI or
slash commands**, never the UI. The Cytoscape renderer is vendored locally, so
the dashboard makes zero third-party network requests.

> The screenshots below are live captures of the dashboard running against the
> bundled [`examples/sample-vault`](examples/sample-vault) demo data (8 sources,
> 20 entities, 73 edges), rendered by the fully-offline script runner — so you
> can reproduce them with the [Quickstart](#quickstart-60-seconds) above.

### Interactive knowledge graph

A Cytoscape.js canvas colours nodes by kind (person · org · date · …), sizes
them by degree, and offers force / concentric / circle / breadthfirst / grid
layouts. Click any node to trace its edges and evidence.

<div align="center">
  <img src="assets/dashboard/06-graph-hero.png" alt="cogvault dashboard — knowledge graph rendered with Cytoscape.js" width="900" />
</div>

### Entity browser → provenance

Browse every extracted entity (filter by kind, search canonical names and
aliases, sorted by graph degree), then click through to the exact edges and
**evidence chunks** that justify each one — the chain that makes citations
verifiable.

<table>
  <tr>
    <td width="50%"><img src="assets/dashboard/02-entities.png" alt="entity browser table" /></td>
    <td width="50%"><img src="assets/dashboard/03-entity-evidence.png" alt="entity evidence side panel showing edges and source chunks" /></td>
  </tr>
  <tr>
    <td align="center"><sub><b>Entity browser</b> — kind filter, search, degree-ranked</sub></td>
    <td align="center"><sub><b>Evidence panel</b> — edges + source chunks for the selected entity</sub></td>
  </tr>
</table>

### Query runner

Ask a question and inspect the ranked, scored chunks behind an answer — switch
between **hybrid / FTS / vector / graph** retrieval and `k` live, with the
source file path shown for every hit.

<div align="center">
  <img src="assets/dashboard/05-query.png" alt="cogvault dashboard — hybrid query runner with scored, sourced results" width="900" />
</div>

## Command reference

`init` · `version` · `doctor` · `vault create|list|rebuild|export|link|delete` ·
`ingest` · `extract-entities` · `build-graph` · `normalize-kinds` · `query` ·
`answer` · `forget` · `reindex` · `dedupe` · `jobs list|show|cancel` ·
`dashboard`

Full detail in [docs/commands.md](docs/commands.md).

## Configuration

| Env var | Purpose | Default |
|---|---|---|
| `COGVAULT_HOME` | Override the brain-home data directory | platform data dir |
| `COGVAULT_LANE2_WORKERS` | Lane-2 (entity/graph) concurrency | `min(8, cpu_count)` |
| `COGVAULT_STRUCTURED_RUNNER_MODEL` | Model for structured-output personas | `haiku` |
| `COGVAULT_NO_NETWORK` | Disable model/asset downloads | unset |
| `COGVAULT_PERF` | Enable gated performance tests | unset |
| `CLAUDE_HOME` | Claude Code's own home (where `init` writes artifacts) | Claude Code default |

By default your data lives in the platform data directory (`platformdirs`):
`%LOCALAPPDATA%\cogvault` on Windows, `~/Library/Application Support/cogvault`
on macOS, `~/.local/share/cogvault` on Linux. Override with `COGVAULT_HOME`.

## Privacy & security

- **No cloud LLM calls, ever.** cogvault delegates AI work to your local
  `claude` / `codex` CLIs, or a built-in deterministic script runner. It does
  not embed an API key or phone home.
- **No telemetry.** Nothing is collected or transmitted.
- **Ingested code is never executed.** Repos are treated as data; cogvault does
  static analysis only.

See [SECURITY.md](SECURITY.md) to report a vulnerability.

## Performance

Lane 2 fans entity extraction out across `COGVAULT_LANE2_WORKERS` threads, each
batch carrying `chunk_indices` provenance; edges are inferred per-chunk so every
relationship keeps its `evidence_chunk_id`. Tune throughput with the worker
count and the `COGVAULT_STRUCTURED_RUNNER_MODEL` knob. A gated performance suite
(`COGVAULT_PERF=1`) asserts budgets for `init`, `doctor`, graph build, and cold
hybrid retrieval.

## FAQ

**Does it work without Claude Code or Codex?** Yes — the script runner handles
every persona deterministically. You get fewer entities and simpler edges, but
the full pipeline, retrieval, and citations work offline.

**Is my data ever uploaded?** No. See [Privacy & security](#privacy--security).

**Can I open the vault in other markdown apps?** Yes — the `notes/` tree is plain
markdown with `[[wiki-links]]`, so any editor that reads markdown can open it.

## Roadmap

- Richer cross-vault graph fusion and entity resolution
- More document archetypes and parsers
- Optional self-hosted local model runner

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). cogvault is built test-first; the suite
must stay green (`pytest -q`) and lint-clean (`ruff check . && ruff format --check .`).

## License

[MIT](LICENSE) © Mohsin Karim.

## Acknowledgements

Inspired by Vannevar Bush's 1945 *memex* — a personal, associative
memory-extending machine — and by the plain-markdown, link-everything ethos
of modern note-taking tools. Built on [LanceDB](https://lancedb.com),
[fastembed](https://github.com/qdrant/fastembed),
[Cytoscape.js](https://js.cytoscape.org), and
[Typer](https://typer.tiangolo.com).
