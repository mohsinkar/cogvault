---
name: cogvault:ask
description: Ask a question against a vault and return a cited answer.
allowed-tools: [Bash, Read]
---

# /cogvault:ask

Plan retrieval, fuse vector + FTS + graph, generate an answer with
inline [^id] citations, and verify each citation.

When invoked, run:

```
cogvault answer "$ARGUMENTS"
```

Then present the answer body with its footnote map and a one-line note
on retrieval mode + verifier verdict.
