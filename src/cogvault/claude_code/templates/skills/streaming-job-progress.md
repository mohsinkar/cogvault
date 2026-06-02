---
name: streaming-job-progress
description: Tail a detached cogvault job's progress events and surface them to the user.
agent: shared
version: 0.1
---

# Streaming Job Progress

## When to use
A subcommand was launched with `--detach`, or a long-running operation
(ingest, build-graph, reindex) is in flight.

## How

```
cogvault jobs tail <job-id>
```

Emits one JSON event per line: `{stage, pct, message}`.

## What to report back
- Periodic progress lines (every ~5% or new stage).
- Final job summary on completion (success / failure + counts).
