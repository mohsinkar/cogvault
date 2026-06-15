# cogvault — Brand Guide

## Name & meaning

**cogvault** fuses two ideas that define the product.

- **cog** — *cognition*, and the machined-instrument motif of interlocking gears. cogvault is a thinking machine you operate, not a black box you query. The cog evokes precision, mechanism, and parts that mesh into something larger than themselves.
- **vault** — your data stays local and secure. The vault is the promise: every byte you put in stays on your machine. It reinforces the local-first guarantee at the level of the name itself.

Together: a machined instrument for cognition, sealed inside a vault that never opens to the cloud.

Written lowercase as `cogvault` in running text, headers, and code. PyPI distribution and import package are both `cogvault`; the CLIs are `cogvault` and `cogvaultctl`.

## Tagline

> **A second brain that never leaves your machine.**

## Positioning

cogvault is a local-first, Claude-Code-native second brain. Drop in documents, code, and notes; it parses, chunks, embeds, extracts entities, and builds a plain-markdown vault plus a SQLite knowledge graph and a local vector index — then answers natural-language questions with inline, verified citations. Every byte stays on your machine: cogvault never calls cloud LLM APIs. It delegates all AI work to your locally installed Claude Code (`claude`) and Codex (`codex`) CLIs, with a deterministic script runner as fallback, and it never executes the code you ingest — static analysis only.

## Voice & tone

cogvault speaks like a well-built instrument panel: confident, precise, and quiet about it.

- **Confident, not hypey.** State what the system does and let the capability carry the weight. No superlatives, no growth-hacking energy, no exclamation points.
- **Precise.** Name things exactly — "verified citations," "bi-temporal graph," "static analysis." Vague benefit-speak undermines a tool people trust with their data.
- **Instrument-panel / cockpit.** The product is operational, not decorative. Copy reads like readouts and controls: clear labels, real numbers, honest status. Green means OK; yellow means attention; red means stop.
- **Local-first as a value, not a footnote.** When privacy is relevant, say it plainly and move on. We don't oversell it; we just never break it.

Avoid: marketing clichés ("supercharge," "unleash," "game-changing"), anthropomorphizing the AI, and any language implying cloud processing.

## Color palette

The palette is the dark cockpit theme from the dashboard. Backgrounds recede; the electric-green accent carries primary actions and "OK" state; warn/fail/info follow standard semantics.

| Token | Hex | Usage |
| --- | --- | --- |
| base / background | `#0c0e12` | App background, lowest layer |
| panel | `#161922` | Cards, primary panels |
| panel-alt | `#1d212c` | Nested / secondary panel surfaces |
| border | `#2a2f3a` | Default dividers and panel borders |
| border-hi | `#3a4150` | Emphasized / hover borders |
| text | `#d6dae3` | Primary text |
| text-dim | `#7f8597` | Secondary text, labels, captions |
| accent (electric green) | `#62fa8c` | Primary action, OK / success state |
| accent-dark | `#2fb15a` | Accent hover/pressed, darker accent fills |
| warn | `#ffaa00` | Warnings, attention (yellow) |
| fail | `#ff4d4d` | Errors, destructive, failure (red) |
| info | `#6ec5ff` | Informational highlights, links (blue) |

**Semantic usage**

- **accent** (`#62fa8c`) — primary action and OK/success state.
- **warn** (`#ffaa00`) — yellow; needs attention.
- **fail** (`#ff4d4d`) — red; error or destructive.
- **info** (`#6ec5ff`) — blue; informational.

Use the accent sparingly so it stays meaningful — it should read as "the live, healthy thing on screen," not a fill color.

## Logo direction

The mark is **minimal and geometric**, built to read cleanly at **16px on a dark background** (favicon, tab, CLI badge) and to scale up without added detail. Single-weight, single-color where possible, with the electric-green accent as the obvious one-color treatment on dark. It should feel machined and exact — no gradients, no soft shadows, no literal brain imagery.

Candidate motifs:

- **Hexagonal cog / vault-door hybrid** — a hex outline whose teeth double as the spokes of a vault door; says "mechanism" and "secured" at once.
- **Node-graph "synapse" mark** — a small cluster of connected nodes evoking the knowledge graph and cognition.
- **"C" monogram cut like a gear** — a single letterform with gear-tooth notches, the most compact option for 16px.

The final logo asset is **pending**. When chosen, it will ship as:

- `assets/logo.svg` — full lockup
- `assets/icon.svg` — square app/favicon mark
- a **512px PNG** for stores and social cards

---

*cogvault · v0.3.0 · MIT · author Mohsin Karim · https://github.com/mohsinkar/cogvault*
