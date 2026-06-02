---
name: reporting-status
description: Run cogvault doctor and summarise installed runners, config issues, and stale state.
agent: scout
version: 0.1
---

# Reporting Status

## When to use
"Is cogvault set up?", "what runners do I have?", "doctor", "is anything
broken?".

## How
Run the cogvault toolbelt subcommand:

```
cogvault doctor [--vault <name>] [--json]
```

## What to report back
- Per-check status (config, runners, vaults, indexes).
- Top 3 next actions if any check failed.
