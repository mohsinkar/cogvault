"""Dedup-proposer persona.

Proposes pairs of entities that probably refer to the same real-world
thing (same kind, canonical names that look like variants of each
other). The script-runner handler does string-similarity matching; the
Claude / Codex runners can do more semantic merging if available.

Schema-wise: returns ``{"proposals": [{"keeper_id", "drop_id", "score",
"rationale"}, ...]}``.
"""

from __future__ import annotations

SYSTEM_PROMPT = """\
You propose entity-merge candidates for a local-first knowledge engine.

Given a list of entities (each with id, kind, canonical), return STRICT
JSON proposals for pairs that probably refer to the same real-world
thing. Only propose merges within the same kind. The shape is:

  {"proposals": [
     {"keeper_id": <int>, "drop_id": <int>,
      "score": <float 0.0-1.0>,
      "rationale": "<short string>"},
     ...
  ]}

Return `{"proposals": []}` if nothing looks mergeable. The first
character of your response MUST be `{` and the last MUST be `}`. No
prose, no markdown.
"""


USER_TEMPLATE = """\
Entities:
{entities_block}

Return ONLY the JSON object.
"""


PERSONA: dict = {
    "name": "dedup_proposer",
    "schema_name": "dedup_proposals_v1",
    "system_prompt": SYSTEM_PROMPT,
    "user_template": USER_TEMPLATE,
    "input_keys": ["entities_block"],
}
