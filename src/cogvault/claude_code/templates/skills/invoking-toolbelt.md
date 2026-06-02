---
name: invoking-toolbelt
description: Shared rules for shelling out to the cogvault CLI safely and parsing its JSON output.
agent: shared
version: 0.1
---

# Invoking Toolbelt

## When to use
Any sub-agent that needs to call `cogvault <subcommand>` from Bash.

## How
- Always pass `--json` when the result needs to be parsed.
- Quote user input. Never interpolate raw `$ARGUMENTS` into a shell
  string without quoting.
- Capture both stdout and exit code; treat non-zero as failure.

## What to report back
- Subcommand invoked, exit code, and a parsed summary of the JSON body.
