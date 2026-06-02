---
name: merging-entities
description: Merge duplicate or alias entities in the graph.
agent: cartographer
version: 0.1
---

# Merging Entities

## When to use
The user spots two nodes that are the same thing ("Jane Doe" vs "J.
Doe"), or `cogvault doctor` flags suspected duplicates.

## How

```
cogvault build-graph --vault <name> --merge <id-a> <id-b>
```

The merge is recorded in the bi-temporal graph; nothing is destroyed.

## What to report back
- Surviving entity id and the alias list after merge.
- Edges that were rewritten as a result.
