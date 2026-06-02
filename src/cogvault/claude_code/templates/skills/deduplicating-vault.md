---
name: deduplicating-vault
description: Find and remove duplicate documents / chunks / entities in a vault.
agent: curator
version: 0.1
---

# Deduplicating Vault

## When to use
The user asks to "dedupe", or `cogvault doctor` reports duplicates.

## How
Run the cogvault toolbelt subcommand:

```
cogvault dedupe --vault <name> [--dry-run]
```

Always run `--dry-run` first and confirm with the user before deleting.

## What to report back
- Duplicates found (count + sample ids).
- Rows that would be (or were) removed and which canonical row wins.
