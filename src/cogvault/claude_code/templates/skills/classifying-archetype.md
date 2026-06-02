---
name: classifying-archetype
description: Classify each ingested document into an archetype (resume, RFP, contract, note, repo, etc.).
agent: librarian
version: 0.1
---

# Classifying Archetype

## When to use
Always - runs implicitly during ingest. Invoke explicitly when the user
asks "why was this filed as X?".

## How
Inspect the recorded archetype label in the ingest job result:

```
cogvault ingest <path> --json | jq '.documents[].archetype'
```

## What to report back
- Per-document archetype + confidence.
- Suggested manual override (`cogvault vault relabel <doc-id> <archetype>`).
