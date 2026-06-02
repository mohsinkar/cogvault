"""Claude CLI runner adapter.

Spawns the local ``claude`` binary as a subprocess, pipes the prompt to stdin,
captures stdout as the model response, and returns a :class:`RunnerResult`.

It is fully self-contained. For structured personas it uses
``--json-schema`` + ``--tools ""`` + ``--output-format json`` to keep Claude
Code in schema-conformant JSON mode rather than treating the prompt as a
coding task.

This is a synchronous adapter to satisfy ``cogvault.runners.base.Runner``
(sync ``invoke``). The subprocess shape and flag set are preserved; only the
asyncio plumbing is swapped for
``subprocess.run``.

RunnerRequest mapping:
    - ``req.input["prompt"]``               -> stdin payload (required)
    - ``req.input["expected_output_schema"]`` -> schema name resolved against
      ``schemas/<name>.schema.json`` to enable structured-output mode
    - ``req.schema`` (dict)                 -> alternative inline schema; takes
      precedence over the named lookup
    - ``req.timeout_seconds``               -> subprocess timeout
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from typing import Any

from cogvault.runners.base import RunnerRequest, RunnerResult
from cogvault.runners.schemas import SCHEMAS_DIR

_AUTH_MARKERS = ("not authenticated", "401", "unauthorized", "please log in")

# One-line system prompt that overrides Claude Code's default coding-agent
# system prompt. Pairs with --tools "" to keep the model strictly in
# JSON-output mode for structured personas.
_STRUCTURED_SYSTEM_PROMPT = (
    "You produce JSON output only. No prose. No tool use. "
    "Conform to the provided JSON schema exactly."
)


class ClaudeCliRunner:
    """Run agent tasks through the locally installed ``claude`` CLI."""

    name = "claude-cli"

    # When true, structured requests (non-empty schema) are invoked with
    # --json-schema / --tools "" / --output-format json — the schema-validated
    # structured-output surface of Claude Code. Subclasses for other CLIs
    # (Codex) flip this off; their binaries don't share Claude Code's flag
    # surface.
    supports_structured_output_mode: bool = True

    def __init__(self, *, bin_path: str = "claude") -> None:
        self.bin_path = bin_path

    # ------------------------------------------------------------------
    # Runner protocol
    # ------------------------------------------------------------------

    def _launch_prefix(self) -> list[str] | None:
        """Resolve ``bin_path`` to a launchable argv prefix, or ``None`` if it
        is not on PATH.

        ``shutil.which`` resolves the real path including extension. On Windows
        the CLI is typically an npm-installed ``.cmd``/``.bat`` shim, which
        ``CreateProcess`` cannot execute directly (``subprocess.run(["claude"])``
        raises ``FileNotFoundError`` because only ``.exe`` is auto-resolved) --
        batch shims must run through ``cmd /c``. A real ``.exe`` or a Unix
        binary is launched directly.
        """
        exe = shutil.which(self.bin_path)
        if not exe:
            return None
        if exe.lower().endswith((".cmd", ".bat")):
            return ["cmd", "/c", exe]
        return [exe]

    def available(self) -> bool:
        prefix = self._launch_prefix()
        if prefix is None:
            return False
        try:
            proc = subprocess.run(
                [*prefix, "--version"],
                capture_output=True,
                timeout=5.0,
            )
        except (FileNotFoundError, OSError, subprocess.TimeoutExpired):
            return False
        return proc.returncode == 0

    def invoke(self, req: RunnerRequest) -> RunnerResult:
        start = time.perf_counter()
        prompt = self._prompt_from_request(req)
        if not prompt:
            return self._fail(start, "missing-prompt")

        structured_flags, schema_err = self._build_structured_flags(req)
        if schema_err is not None:
            return self._fail(start, schema_err)

        prefix = self._launch_prefix()
        if prefix is None:
            return self._fail(start, "binary-not-found")

        try:
            if structured_flags is not None:
                argv = [*prefix, *structured_flags]
            else:
                argv = [*prefix]
            proc = subprocess.run(
                argv,
                input=prompt.encode("utf-8"),
                capture_output=True,
                timeout=float(req.timeout_seconds),
            )
        except FileNotFoundError:
            return self._fail(start, "binary-not-found")
        except subprocess.TimeoutExpired:
            return self._fail(start, "cli-timeout")
        except OSError as exc:
            return self._fail(start, f"os-error: {exc}")

        if proc.returncode != 0:
            err_text = (proc.stderr or b"").decode("utf-8", "replace")
            err_lower = err_text.lower()
            if any(m in err_lower for m in _AUTH_MARKERS):
                return self._fail(start, "auth-failed")
            return self._fail(start, f"exit {proc.returncode}: {err_text[:500]}")

        text = (proc.stdout or b"").decode("utf-8", "replace")

        if structured_flags is not None:
            parsed = self._parse_structured_envelope(text)
            if isinstance(parsed, dict) and parsed.get("__error__"):
                return self._fail(start, parsed["__error__"])
        else:
            parsed = self._extract_json(text)

        if parsed is None:
            # Non-structured personas may legitimately return free-form text
            # (e.g. chat composer). Wrap it as {"text": ...} the way the
            # legacy streaming-fallback did.
            if structured_flags is None and text.strip():
                return self._ok(start, {"text": text.strip()})
            err_code = "empty-output" if structured_flags is not None else "invalid-json"
            return self._fail(start, err_code)

        return self._ok(start, parsed)

    # ------------------------------------------------------------------
    # Helpers (preserved from agent_runtime/runners/claude_cli.py)
    # ------------------------------------------------------------------

    def _prompt_from_request(self, req: RunnerRequest) -> str:
        for key in ("prompt", "instructions", "text"):
            v = req.input.get(key)
            if isinstance(v, str) and v:
                return v
        return ""

    def _build_structured_flags(self, req: RunnerRequest) -> tuple[list[str] | None, str | None]:
        if not self.supports_structured_output_mode:
            return None, None

        schema_json_str: str | None = None

        # Inline schema dict on the request takes precedence.
        if isinstance(req.schema, dict) and req.schema:
            schema_json_str = json.dumps(req.schema)
        else:
            schema_name = req.input.get("expected_output_schema")
            if isinstance(schema_name, str) and schema_name:
                schema_path = SCHEMAS_DIR / f"{schema_name}.schema.json"
                if not schema_path.exists():
                    return None, f"schema-not-found: {schema_name}"
                try:
                    schema_json_str = schema_path.read_text(encoding="utf-8")
                except OSError as exc:
                    return None, f"schema: {exc}"

        if schema_json_str is None:
            return None, None

        model_name = os.environ.get("COGVAULT_STRUCTURED_RUNNER_MODEL", "haiku")
        flags = [
            "--tools",
            "",
            "--system-prompt",
            _STRUCTURED_SYSTEM_PROMPT,
            "--setting-sources",
            "",
            "--disable-slash-commands",
            "--no-session-persistence",
            "--model",
            model_name,
            "--json-schema",
            schema_json_str,
            "-p",
            "--output-format",
            "json",
        ]
        return flags, None

    def _parse_structured_envelope(self, text: str) -> dict[str, Any] | None:
        """Parse the ``--output-format json`` envelope from Claude Code.

        Returns:
        - ``dict`` payload (from ``structured_output`` or ``_extract_json(result)``)
        - ``{"__error__": "..."}`` for API-level error envelope (``is_error: true``)
        - ``None`` if neither structured_output nor parseable result text
        """
        if not text:
            return None
        try:
            envelope = json.loads(text.strip())
        except json.JSONDecodeError:
            return self._extract_json(text)

        if not isinstance(envelope, dict):
            return self._extract_json(text)

        if envelope.get("is_error") is True:
            subtype = envelope.get("subtype") or "unknown"
            return {"__error__": f"api-error: {subtype}"}

        structured = envelope.get("structured_output")
        if isinstance(structured, dict):
            return structured

        result_field = envelope.get("result")
        if isinstance(result_field, str) and result_field.strip():
            return self._extract_json(result_field)

        return None

    def _extract_json(self, text: str) -> dict[str, Any] | None:
        """Extract the last balanced top-level JSON object from ``text``.

        Tolerates banners/preambles that CLIs sometimes prepend.
        """
        if not text:
            return None
        stripped = text.strip()
        if stripped.startswith("{"):
            try:
                obj = json.loads(stripped)
            except json.JSONDecodeError:
                obj = None
            if isinstance(obj, dict):
                return obj

        candidates: list[tuple[int, int]] = []
        depth = 0
        start = -1
        for i, ch in enumerate(text):
            if ch == "{":
                if depth == 0:
                    start = i
                depth += 1
            elif ch == "}":
                if depth > 0:
                    depth -= 1
                    if depth == 0 and start != -1:
                        candidates.append((start, i + 1))

        for s, e in reversed(candidates):
            try:
                obj = json.loads(text[s:e])
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                return obj
        return None

    # ------------------------------------------------------------------
    # Result helpers
    # ------------------------------------------------------------------

    def _ok(self, start: float, output: dict[str, Any]) -> RunnerResult:
        return RunnerResult(
            output=output,
            runner=self.name,
            duration_ms=int((time.perf_counter() - start) * 1000),
        )

    def _fail(self, start: float, error: str) -> RunnerResult:
        return RunnerResult(
            output={},
            runner=self.name,
            duration_ms=int((time.perf_counter() - start) * 1000),
            error=error,
        )
