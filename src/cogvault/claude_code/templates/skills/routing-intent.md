---
name: routing-intent
description: Classify a user utterance into one of the cogvault sub-agent intents (ingest, ask, structure, curate, scout).
agent: master-second-brain
version: 0.1
---

# Routing Intent

## When to use
First step of every cogvault conversation. Look at the user's message,
infer which sub-agent should handle it, and dispatch.

## How
Pattern-match the user's verbs against the dispatch table in
`master-second-brain.md`. When uncertain, ask one clarifying question.

## What to report back
- Chosen sub-agent and a one-line reason.
- Any clarifying assumption you made about the target vault.
