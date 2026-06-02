---
name: orchestrating-multi-vault
description: Plan and run an operation that spans more than one vault (linked ingest, cross-vault ask).
agent: master-second-brain
version: 0.1
---

# Orchestrating Multi-Vault

## When to use
The user asks something that touches more than one vault, e.g.
"compare what client A and client B asked us for" or "ingest this into
both work and personal".

## How
1. Resolve the set of vaults via `cogvault vault list --json`.
2. Dispatch the appropriate sub-agent per vault.
3. Merge per-vault results before reporting.

## What to report back
- Per-vault outcome plus a top-level summary.
- Any vault that errored, so the user can retry it.
