# Commands

Every `cogvault` subcommand. `cogvault --help` and `cogvault <cmd>
--help` print the same flags.

## init

Create or refresh the brain home and `~/.claude/` artifacts.

```
cogvault init [--home PATH] [--refresh] [--no-claude-files]
```

- `--home`: override brain-home location (also via `COGVAULT_HOME`).
- `--refresh`: rewrite all `~/.claude/` artifacts (user edits lost).
- `--no-claude-files`: skip writing `~/.claude/` (CLI-only setup).

## version

Show cogvault and schema versions.

```
cogvault version
```

## vault

Vault administration.

```
cogvault vault create <name> [--archetype general]
cogvault vault list
cogvault vault rebuild <name>            # re-derive indexes
cogvault vault export <name> --out PATH
cogvault vault link <a> <b>              # link two vaults in registry
cogvault vault delete <name> [--purge]   # --purge also rm -rf the dir
```

## ingest

Walk a path, parse + chunk + embed every supported file, kick off
entity extraction + graph build.

```
cogvault ingest PATH --vault <name> [--workers N] [--detach] [--job ID]
```

- `--workers 0` (default) uses `cpu_count - 1`.
- `--detach` spawns a background `cogvaultctl run-job <id>` and returns
  the job id immediately. Recommended for >200 files.

Output (non-detached): JSON `{"job_id", "ingested", "skipped",
"failed", "cancelled", "entities_added", ..., "graph": {...}}`.

## extract-entities

Run the entity-extractor persona over all chunks in a vault.

```
cogvault extract-entities --vault <name> [--script-only] [--batch N]
```

`--script-only` forces the deterministic regex extractor (no LLM).

## build-graph

Materialize `~/.cogvault/vaults/<name>/.cogvault/graph.json` from the
current entities + edges.

```
cogvault build-graph --vault <name>
```

## query

Run a single query and dump the ranked chunks (no LLM answerer).

```
cogvault query "search string" --vault <name> [--mode hybrid|vector|fts|graph] [-k 12]
```

## answer

Full Q&A: query plan -> retrieval -> answerer persona -> cited prose.

```
cogvault answer "what is X?" --vault <name> [--k 8] [--script-only]
```

## forget

Remove a source. Default is soft-delete (`valid_to` set, rows kept).

```
cogvault forget SOURCE_PATH --vault <name> [--hard]
```

`--hard` deletes rows for real.

## reindex

Re-derive an index without re-ingesting source files.

```
cogvault reindex --vault <name> --scope fts|graph|entities|vectors|all [--script-only] [--no-download]
```

## dedupe

Propose entity merges; optionally apply them.

```
cogvault dedupe --vault <name> [--auto] [--script-only]
```

`--auto` applies every proposal above the configured score threshold.
Without `--auto` only the JSON proposal list is printed.

## jobs

```
cogvault jobs list                       # all jobs across vaults
cogvault jobs show <job_id>              # full job state + result.json
cogvault jobs cancel <job_id>            # writes cancel.flag; cooperative
```

## doctor

Run the 11 health checks.

```
cogvault doctor [--fix]   # --vault and --quick are reserved (accepted, not yet active)
```

`--fix` runs the registered fixers for failing checks (brain home
create, claude artifact rewrite). Anything else is a manual fix --
read the hint in the output.

Exit code: 0 if no checks failed, 1 otherwise.
