---
name: extracting-entities
description: Run the entity extractor across new or changed chunks in a vault.
agent: cartographer
version: 0.1
---

# Extracting Entities

## When to use
After ingest, or when the user asks about entities/people/orgs and the
vault has unprocessed chunks.

## How
Run the cogvault toolbelt subcommand:

```
cogvault extract-entities --vault <name> [--since <iso>]
```

## What to report back
- Entity counts by kind (person, org, project, topic, file).
- Any chunks that failed extraction (timeout, parse error).
