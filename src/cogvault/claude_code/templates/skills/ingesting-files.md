---
name: ingesting-files
description: Drive the cogvault ingest pipeline for one or more paths into a vault.
agent: librarian
version: 0.1
---

# Ingesting Files

## When to use
The user wants to import documents, notes, or repos into a vault.

## How
Run the cogvault toolbelt subcommand:

```
cogvault ingest <path> [--vault <name>] [--detach]
```

Use `--detach` for batches over ~50 files so progress can be streamed.

## What to report back
- Job ID, vault, file count, archetypes detected.
- Any files that were skipped (binary, oversized, parse error).
