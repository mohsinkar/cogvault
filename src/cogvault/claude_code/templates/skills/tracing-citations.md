---
name: tracing-citations
description: Resolve a [^chunk-id] marker back to its source file, byte range, and surrounding context.
agent: scout
version: 0.1
---

# Tracing Citations

## When to use
The user clicks "show source" on an answer, or asks "where did this
come from?".

## How

```
cogvault answer --trace <chunk-id> --vault <name>
```

Returns the source path, byte range, and the chunk text.

## What to report back
- Source file path + byte range.
- The exact chunk text and one paragraph of surrounding context.
