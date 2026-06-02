---
name: cogvault:dedupe
description: Find and remove duplicate documents / chunks / entities in a vault.
allowed-tools: [Bash, Read]
---

# /cogvault:dedupe

Destructive: prefer --dry-run first and confirm with the user.

When invoked, run:

```
cogvault dedupe "$ARGUMENTS"
```

Then summarise: duplicates found, rows removed, canonical rows kept.
