---
name: rebuilding-indexes
description: Rebuild LanceDB, FTS, and graph indexes for a vault.
agent: curator
version: 0.1
---

# Rebuilding Indexes

## When to use
After a forget/dedupe, after a schema migration, or when retrieval
returns stale results.

## How
Run the cogvault toolbelt subcommand:

```
cogvault reindex --vault <name> [--target vector|fts|graph|all]
```

## What to report back
- Indexes rebuilt and their new row counts.
- Wall-clock time per index so the user can plan large rebuilds.
