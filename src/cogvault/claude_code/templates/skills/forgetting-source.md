---
name: forgetting-source
description: Remove a source document (and all its chunks, entities, edges) from a vault.
agent: curator
version: 0.1
---

# Forgetting Source

## When to use
The user wants to delete a specific file / source from the vault.

## How
Run the cogvault toolbelt subcommand:

```
cogvault forget <source-id-or-path> --vault <name>
```

Confirm destructive action with the user before invoking without
`--dry-run`.

## What to report back
- Chunks, entities, and edges removed.
- Suggested follow-up: `cogvault reindex` if hybrid retrieval is hot.
