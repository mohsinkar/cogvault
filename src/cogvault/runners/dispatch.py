"""Helper for building :class:`RunnerRequest` objects from persona definitions.

Pre-v0.1.4 the CLI commands built RunnerRequest with just ``input={"text": ...}``,
which meant ClaudeCliRunner saw no rendered prompt and no schema -- so the
``_build_structured_flags`` path returned ``(None, None)`` and claude was
invoked as a bare chat session against the raw chunk text. Claude responded
conversationally and zero entities were persisted.

:func:`build_request` renders the persona's ``user_template`` against the
caller-supplied ``input_data``, attaches the persona's ``system_prompt`` and
``schema_name`` (so the structured-output flags fire), and -- importantly --
also splats the raw ``input_data`` so :class:`ScriptRunner` (which reads
``input["text"]`` / ``input["entities"]`` directly) still works.
"""

from __future__ import annotations

from typing import Any

from cogvault.runners.base import RunnerRequest
from cogvault.runners.personas import ALL_PERSONAS, load_schema, render_user


def build_request(
    persona_name: str,
    input_data: dict[str, Any],
    timeout: int = 120,
) -> RunnerRequest:
    """Build a RunnerRequest fit for both LLM runners and ScriptRunner.

    Parameters
    ----------
    persona_name:
        Key into :data:`ALL_PERSONAS`.
    input_data:
        Raw input fields. Keys matching the persona's ``input_keys`` are
        substituted into ``user_template``; all keys are also passed through
        on the request input so the script-runner fallback can read them.
    timeout:
        Subprocess timeout for LLM runners (seconds).
    """

    persona = ALL_PERSONAS[persona_name]
    rendered = render_user(persona_name, input_data)
    payload: dict[str, Any] = {
        # for LLM runners (claude_cli, codex_cli)
        "prompt": rendered,
        "system_prompt": persona["system_prompt"],
        "expected_output_schema": persona["schema_name"],
        # for ScriptRunner (it reads these keys directly)
        **input_data,
    }
    return RunnerRequest(
        persona=persona_name,
        input=payload,
        schema=load_schema(persona["schema_name"]),
        timeout_seconds=timeout,
    )


__all__ = ["build_request"]
