---
name: answering-with-citations
description: Generate a grounded answer with [^id] citation markers tied to the retrieved chunks.
agent: oracle
version: 0.1
---

# Answering With Citations

## When to use
After retrieval returns chunks. This is the user-visible answer step.

## How
Run the cogvault toolbelt subcommand:

```
cogvault answer "<question>" --vault <name>
```

The agent must keep `[^chunk-id]` markers verbatim; do not paraphrase
them into prose footnotes.

## What to report back
- The answer body with inline `[^id]` markers.
- A footnote section mapping each id to its source file + range.
