---
name: parsing-documents
description: Decide which parser to use for a given file type and explain parser fallbacks.
agent: librarian
version: 0.1
---

# Parsing Documents

## When to use
A specific document fails to ingest or the user asks why a file was
skipped. Also used implicitly during `cogvault ingest`.

## How
Inspect the file extension and contents:

```
cogvault ingest <path> --dry-run
```

Reports the parser chain (pdf -> pdfminer, docx -> python-docx, etc.).

## What to report back
- Parser chosen and any fallback used.
- Byte/char count extracted, or the failure reason.
