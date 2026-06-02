---
name: routing-to-vault
description: Decide which vault a new ingest belongs to when the user did not specify.
agent: librarian
version: 0.1
---

# Routing to Vault

## When to use
User asks to "ingest this" without naming a vault, or the source path
matches multiple registered vault roots.

## How
List vaults and match by topic/path prefix:

```
cogvault vault list --json
```

If ambiguous, ask the user; never silently default to the wrong vault.

## What to report back
- Vault chosen + a one-line reason.
- Any other vaults that also matched (so the user can override).
