---
name: cogvault:forget
description: Remove a source (and its chunks/entities/edges) from a vault.
allowed-tools: [Bash, Read]
---

# /cogvault:forget

Destructive: confirm with the user before invoking without --dry-run.

When invoked, run:

```
cogvault forget "$ARGUMENTS"
```

Then summarise: rows removed by table, and suggest /cogvault:reindex.
