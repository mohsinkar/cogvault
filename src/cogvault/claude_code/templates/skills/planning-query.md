---
name: planning-query
description: Pick a retrieval mode (vector / graph / SQL / hybrid) for the user question.
agent: oracle
version: 0.1
---

# Planning Query

## When to use
Always - first step of `cogvault answer`. The planner runs implicitly,
but call this skill out loud when explaining what cogvault is doing.

## How

```
cogvault query "<question>" --vault <name> --explain
```

`--explain` returns the chosen mode, weights, and candidate count.

## What to report back
- Mode picked and a one-line reason.
- Any fallback that kicked in (e.g. graph empty -> vector only).
