---
name: hybrid-retrieval
description: Fuse vector + BM25 + graph candidates with reciprocal rank fusion.
agent: oracle
version: 0.1
---

# Hybrid Retrieval

## When to use
Always for natural-language questions; the planner falls back to a
single mode only when one source is empty.

## How

```
cogvault query "<question>" --vault <name> --mode hybrid
```

Tune fusion weights in `~/.cogvault/config.toml` under `[retrieval]`.

## What to report back
- Top-k chunk ids + their fused scores.
- Per-source contribution counts (vector vs FTS vs graph walk).
