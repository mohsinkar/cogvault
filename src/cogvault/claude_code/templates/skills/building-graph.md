---
name: building-graph
description: Build or refresh the per-vault knowledge graph artifacts.
agent: cartographer
version: 0.1
---

# Building Graph

## When to use
After ingest + extract, or when the user asks for the graph and the
manifest is stale.

## How
Run the cogvault toolbelt subcommand:

```
cogvault build-graph --vault <name>
```

Writes `.knowledge-graph/{graph.json, graph.html, manifest.json}` inside
the vault.

## What to report back
- Node/edge totals, manifest timestamp.
- Path to the new graph.html for the user to open.
