"""Persona definitions for cogvault.

Each persona module exports a ``PERSONA`` dict with this shape::

    PERSONA = {
        "name": str,            # used as RunnerRequest.persona
        "schema_name": str,     # filename (minus .schema.json) in runners/schemas/
        "system_prompt": str,   # multi-line system message
        "user_template": str,   # str.format() template using {placeholder}s
        "input_keys": list[str],# which keys from RunnerRequest.input the
                                # user_template needs (missing keys default to "")
    }

The ``ALL_PERSONAS`` map is keyed by persona name and used by the CLI
commands (M2.4 / M2.5) to hand a persona definition to the RunnerPool.

The prompts here are ported from the canonical YAML personas living in the
parent project's ``personas/`` directory (``document_classifier.yaml``,
``entity_extractor.yaml``, ``graph_builder.yaml``). Handlebars-style
``{{#each}}`` loops were collapsed into a single ``{chunks_block}`` /
``{pairs_block}`` / ``{edge_types_block}`` placeholder that callers
pre-render as a plain string -- this keeps the runtime substitution to
``str.format()`` and avoids pulling Handlebars into cogvault.
"""

from __future__ import annotations

import json
from pathlib import Path

from cogvault.runners.personas import (
    answerer,
    classifier,
    dedup_proposer,
    edge_inferrer,
    entity_extractor,
)

ALL_PERSONAS: dict[str, dict] = {
    p.PERSONA["name"]: p.PERSONA
    for p in (classifier, entity_extractor, edge_inferrer, answerer, dedup_proposer)
}

_SCHEMAS_DIR = Path(__file__).parent.parent / "schemas"


def _load_all_schemas() -> dict[str, dict]:
    """Read every ``*.schema.json`` under ``_SCHEMAS_DIR`` once, at import time.

    v0.3.0 #5p: pre-fix ``load_schema`` did a disk roundtrip on EVERY persona
    invocation. If the package was reinstalled mid-flight (``pipx install
    --force`` etc.) the schemas dir was briefly missing and any in-flight
    ``build_request`` crashed with ``[Errno 2] No such file or directory``.
    Caching at module-import makes persona invocation immune to that race and
    eliminates the per-call disk read in the Lane 2 hot loop.
    """

    cache: dict[str, dict] = {}
    for path in _SCHEMAS_DIR.glob("*.schema.json"):
        name = path.name[: -len(".schema.json")]
        cache[name] = json.loads(path.read_text(encoding="utf-8"))
    return cache


# Built once when this module is first imported. Held in memory for the life of
# the process, so subsequent package reinstalls cannot pull the schemas out
# from under an in-flight job.
SCHEMAS: dict[str, dict] = _load_all_schemas()


def load_schema(schema_name: str) -> dict:
    """Return a JSON Schema by name (without the ``.schema.json`` suffix).

    Served from the import-time :data:`SCHEMAS` cache. Falls back to a disk
    read only for names not present at import (defensive; should not happen in
    normal operation).
    """

    cached = SCHEMAS.get(schema_name)
    if cached is not None:
        return cached
    path = _SCHEMAS_DIR / f"{schema_name}.schema.json"
    return json.loads(path.read_text(encoding="utf-8"))


def render_user(persona_name: str, input_data: dict) -> str:
    """Render the user-template for ``persona_name`` against ``input_data``.

    Missing keys default to an empty string so callers can pass partial input
    without raising ``KeyError`` (useful for tests and for the script-runner
    fallback path that has no real prompt rendering).
    """

    p = ALL_PERSONAS[persona_name]
    values = {k: input_data.get(k, "") for k in p["input_keys"]}
    return p["user_template"].format(**values)


__all__ = ["ALL_PERSONAS", "SCHEMAS", "load_schema", "render_user"]
