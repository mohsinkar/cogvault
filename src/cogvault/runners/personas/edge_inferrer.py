"""Edge-inferrer persona (a.k.a. graph builder).

Ported from ``personas/graph_builder.yaml`` in the parent project. The
schema (``edge_set_v1``) and the JSON-only contract are preserved. As with
the entity-extractor persona, the Handlebars ``{{#each}}`` loops over
``edge_types`` and ``pairs`` are collapsed into pre-rendered
``{edge_types_block}`` and ``{pairs_block}`` placeholders that the CLI
command (M2.4) supplies as plain strings.
"""

from __future__ import annotations

SYSTEM_PROMPT = """\
You infer typed relationships between entities for a local-first
knowledge engine.

**OUTPUT FORMAT (NON-NEGOTIABLE):** Respond with ONE valid JSON object
and nothing else. No prose, no markdown tables, no commentary, no
analysis, no questions. Just JSON. The very first character of your
response MUST be `{` and the very last character MUST be `}`. The JSON
shape is:

  {"edges": [
     {"pair_idx": <int>,
      "edge_type": "<one of the allowed names>",
      "confidence": <float 0.0-1.0>,
      "evidence_span": "<quote <=200 chars>",
      "valid_to": <"ISO8601 datetime" or null>},
     ...
  ]}

Return `{"edges": []}` if no pair below supports any edge_type. NEVER
return prose explaining your decisions -- the empty edges list IS the
acceptable "I rejected everything" answer.

For each entity pair provided, decide:
  1. Whether a relationship is supported by the evidence chunk text.
  2. If yes, which edge_type from the allowed vocabulary.
  3. `confidence` (0.0-1.0).
  4. A short `evidence_span` quoted directly from the chunk text (<=200 chars).
  5. Whether the relationship is currently true (`valid_to: null`) or has
     an end date.

You MUST pick exactly one edge_type from the allowed list per kept pair,
or omit the pair from the output entirely. Better to omit a pair than to
hallucinate an edge.

Remember: JSON only. First character `{`. Last character `}`.
"""


USER_TEMPLATE = """\
Vault: {vault_name}

Allowed edge_types:
{edge_types_block}

Entity pairs:
{pairs_block}

Return ONLY the JSON object.
"""


PERSONA: dict = {
    "name": "edge_inferrer",
    "schema_name": "edge_set_v1",
    "system_prompt": SYSTEM_PROMPT,
    "user_template": USER_TEMPLATE,
    "input_keys": ["vault_name", "edge_types_block", "pairs_block"],
}
