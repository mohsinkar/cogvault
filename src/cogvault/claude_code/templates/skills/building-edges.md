---
name: building-edges
description: Materialise edges between entities from co-occurrence and explicit relationship statements.
agent: cartographer
version: 0.1
---

# Building Edges

## When to use
After `extract-entities`, before the user inspects the graph.

## How
Edges are built as part of:

```
cogvault build-graph --vault <name>
```

The builder runs co-occurrence over chunk windows + uses extracted
relationship statements.

## What to report back
- Edge counts by kind and any top entities by degree.
- Edges with low confidence so the curator can prune.
