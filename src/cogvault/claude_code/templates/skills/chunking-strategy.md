---
name: chunking-strategy
description: Pick the chunk size / overlap for the document type being ingested.
agent: librarian
version: 0.1
---

# Chunking Strategy

## When to use
Edge cases: very long documents, code repos, transcripts. The default
chunker is invoked automatically during ingest.

## How
The default config lives in `~/.cogvault/config.toml`. Override per call:

```
cogvault ingest <path> --chunk-size 800 --chunk-overlap 100
```

## What to report back
- Chunker choice, chunk size, overlap, and rationale.
- Final chunk count per document.
