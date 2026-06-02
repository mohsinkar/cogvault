---
name: cogvault:init
description: Initialise or refresh the cogvault home and ~/.claude artifacts.
allowed-tools: [Bash, Read]
---

# /cogvault:init

Create the brain home, default config, registry, and write the cogvault
agents/skills/commands into ~/.claude.

When invoked, run:

```
cogvault init "$ARGUMENTS"
```

Then summarise: brain home path, vaults dir, and how many artifacts
were written / skipped / preserved.
