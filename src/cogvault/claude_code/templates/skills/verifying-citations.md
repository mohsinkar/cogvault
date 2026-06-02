---
name: verifying-citations
description: Confirm each cited chunk actually supports its claim; regenerate when support is low.
agent: oracle
version: 0.1
---

# Verifying Citations

## When to use
Always - the verifier runs inside `cogvault answer`. Call it out when
explaining a low-confidence response.

## How

```
cogvault answer "<question>" --vault <name> --verify
```

The verifier compares each claim to its cited chunk via substring +
embedding similarity, and regenerates when support falls below threshold.

## What to report back
- Verifier verdict per citation (supported / weak / unsupported).
- Whether the final answer was regenerated and why.
