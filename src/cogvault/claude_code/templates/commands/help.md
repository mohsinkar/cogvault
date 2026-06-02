---
name: cogvault:help
description: List the cogvault slash commands and their one-line descriptions.
allowed-tools: [Read]
---

# /cogvault:help

Surface the available /cogvault:* commands to the user. The canonical set:

- /cogvault:init     - initialise / refresh brain home + ~/.claude artifacts
- /cogvault:ingest   - ingest paths into a vault (cogvault ingest)
- /cogvault:ask      - ask a vault a question with citations (cogvault answer)
- /cogvault:status   - cogvault health summary
- /cogvault:vaults   - list registered vaults
- /cogvault:graph    - build / refresh the knowledge graph
- /cogvault:forget   - remove a source from a vault
- /cogvault:reindex  - rebuild vector / FTS / graph indexes
- /cogvault:dedupe   - find and remove duplicates
- /cogvault:link     - register an existing vault directory
- /cogvault:export   - export a vault snapshot
- /cogvault:doctor   - run cogvault doctor

When invoked, list the commands above and prompt the user to pick one.
