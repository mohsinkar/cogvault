---
name: inventorying-vault
description: List vaults plus per-vault counts of sources, chunks, entities, and edges.
agent: scout
version: 0.1
---

# Inventorying Vault

## When to use
"What vaults do I have?", "how big is my vault?", "show me my brain".

## How
Run the cogvault toolbelt subcommand:

```
cogvault vault list --json
```

For per-vault detail, follow up with `cogvault doctor --vault <name>
--json`.

## What to report back
- Vault names + sizes (sources / chunks / entities / edges).
- Last ingest + last graph build timestamps.
