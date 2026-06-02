---
name: cogvault:ingest
description: Ingest one or more paths into a vault.
allowed-tools: [Bash, Read]
---

# /cogvault:ingest

Run the ingest pipeline (parse -> chunk -> classify -> embed -> FTS).

When invoked, run:

```
cogvault ingest "$ARGUMENTS"
```

Then summarise: vault, files ingested, archetypes detected, chunk
count, and any skipped files.
