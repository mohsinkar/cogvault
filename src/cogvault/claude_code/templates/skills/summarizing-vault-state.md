---
name: summarizing-vault-state
description: Produce a one-paragraph snapshot of a vault (size, last ingest, graph freshness, recent jobs).
agent: master-second-brain
version: 0.1
---

# Summarizing Vault State

## When to use
At the top of a session, or when the user asks "what's in this vault?"
without naming a specific facet.

## How
Run:

```
cogvault vault list --json
```

Then `cogvault doctor --vault <name> --json` for the active vault.

## What to report back
- Vault name, archetype counts, last-ingested timestamp.
- Graph build status (fresh / stale / never built).
- Any open job IDs.
