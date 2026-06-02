---
name: pruning-stale
description: Remove vault rows whose source files no longer exist on disk.
agent: curator
version: 0.1
---

# Pruning Stale

## When to use
The user moved or deleted source files outside cogvault, or `cogvault
doctor` flags missing sources.

## How

```
cogvault reindex --vault <name> --prune-missing [--dry-run]
```

Always dry-run first; confirm with the user before pruning.

## What to report back
- Rows that would be (or were) removed and the missing source paths.
