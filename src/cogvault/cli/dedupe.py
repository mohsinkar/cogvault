"""`cogvault dedupe` command.

Propose entity merges via the dedup_proposer persona. Without ``--auto``
just prints the proposals as JSON. With ``--auto`` applies them via
``VaultRepo.merge_entities`` (rewrites edges + soft-deletes the dropped
entity + appends the dropped canonical as an alias on the keeper).

v0.1.5 #5l: previously this defaulted ``script_only=True``, which forced
the (crude) ``SequenceMatcher`` fallback even when ``claude`` was on
PATH. The build_request + persona wiring was correct, but the CLI never
actually constructed a pool that included :class:`ClaudeCliRunner`, so
proposals were always substring/ratio based -- producing nonsense like
``SQL ~ MySQL`` and ``Go ~ Django`` (low ratio passes the substring
check) and treating ``SOW-001`` / ``SOW-002`` as obvious merges. The
default is now LLM-on (matches the ingest chain post-#5h); use
``--script-only`` to opt back into the offline regex behaviour.

v0.1.5 #5m: ``--auto`` now refuses catastrophic merges by default --
filters proposals by ``--min-score`` (default 0.85), optional ``--kind``,
and skips sequential identifiers like ``SOW-001 ~ SOW-002`` unless
``--include-sequential`` is set. Skipped proposals are surfaced in the
output JSON with a per-proposal ``reason`` so users can see WHY they
were dropped.
"""

from __future__ import annotations

import re
from typing import Any

import orjson
import typer

from cogvault.paths import vault_dir
from cogvault.runners.dispatch import build_request
from cogvault.runners.pool import RunnerPool
from cogvault.runners.script_runner import ScriptRunner
from cogvault.storage.sqlite_repo import VaultRepo

# Matches sequential identifiers like ``SOW-001``, ``PROJ_42``, ``INV-2024``.
# These look textually similar (same prefix, only the digit changes) but
# semantically represent distinct records (e.g. three different SOW contracts).
# By default ``--auto`` will refuse to merge two entities that both match.
_SEQUENTIAL_RE = re.compile(r"^\w+[-_]\d+$")


def _render_entities_block(ents: list[dict]) -> str:
    lines = []
    for e in ents:
        lines.append(f"{e.get('id')}: ({e.get('kind')}) {e.get('canonical')}")
    return "\n".join(lines) if lines else "(none)"


def _make_pool(script_only: bool) -> RunnerPool:
    if script_only:
        return RunnerPool([ScriptRunner()])
    from cogvault.runners.claude_cli import ClaudeCliRunner
    from cogvault.runners.codex_cli import CodexCliRunner

    return RunnerPool([ClaudeCliRunner(), CodexCliRunner(), ScriptRunner()])


def _filter_proposals(
    proposals: list[dict],
    min_score: float,
    kind_filter: str | None,
    include_sequential: bool,
    entities_by_id: dict[int, dict],
) -> tuple[list[dict], list[dict]]:
    """Split proposals into ``(safe_to_apply, skipped_with_reason)``.

    Skip reasons (mutually exclusive, first matching wins):
      - ``min_score``           -- ``score < min_score``
      - ``missing_entity``      -- keeper or drop id not in repo
      - ``kind_mismatch``       -- ``--kind`` set and either side differs
      - ``sequential_identifier`` -- both canonicals match _SEQUENTIAL_RE
                                    and ``--include-sequential`` not set
    """
    safe: list[dict] = []
    skipped: list[dict] = []
    for p in proposals:
        score = float(p.get("score", 0.0))
        if score < min_score:
            skipped.append({**p, "reason": "min_score"})
            continue
        keeper = entities_by_id.get(p.get("keeper_id"))
        drop = entities_by_id.get(p.get("drop_id"))
        if not keeper or not drop:
            skipped.append({**p, "reason": "missing_entity"})
            continue
        if kind_filter and (keeper.get("kind") != kind_filter or drop.get("kind") != kind_filter):
            skipped.append({**p, "reason": "kind_mismatch"})
            continue
        if (
            not include_sequential
            and _SEQUENTIAL_RE.match(keeper.get("canonical") or "")
            and _SEQUENTIAL_RE.match(drop.get("canonical") or "")
        ):
            skipped.append({**p, "reason": "sequential_identifier"})
            continue
        safe.append(p)
    return safe, skipped


def dedupe(
    vault: str = typer.Option(..., "--vault"),
    auto: bool = typer.Option(False, "--auto"),
    script_only: bool = typer.Option(
        False,
        "--script-only/--no-script-only",
        help="Force the offline SequenceMatcher fallback instead of trying claude/codex first.",
    ),
    min_score: float = typer.Option(
        0.85,
        "--min-score",
        help="With --auto: only merge proposals scoring >= this value (0.0-1.0).",
    ),
    kind: str | None = typer.Option(
        None,
        "--kind",
        help="With --auto: only merge proposals where both entities have this kind.",
    ),
    include_sequential: bool = typer.Option(
        False,
        "--include-sequential",
        help=(
            "With --auto: don't skip sequential identifier merges "
            "(e.g. SOW-001 ~ SOW-002). Off by default because these are "
            "almost always distinct records, not duplicates."
        ),
    ),
):
    """Propose (and optionally apply) entity-merge candidates."""
    vd = vault_dir(vault)
    repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
    repo.init()
    ents = repo.list_entities()
    entities_by_id = {e["id"]: e for e in ents}
    pool = _make_pool(script_only=script_only)
    req = build_request(
        "dedup_proposer",
        {
            # rendered block for LLM runners
            "entities_block": _render_entities_block(ents),
            # raw list for ScriptRunner's similarity loop
            "entities": ents,
        },
    )
    res = pool.invoke(req)
    proposals = (res.output or {}).get("proposals", []) if not res.error else []

    out: dict[str, Any] = {"proposals": proposals}

    if auto:
        safe, skipped = _filter_proposals(
            proposals,
            min_score=min_score,
            kind_filter=kind,
            include_sequential=include_sequential,
            entities_by_id=entities_by_id,
        )
        applied = 0
        # apply in score order, skip proposals whose drop_id was already merged
        already_dropped: set[int] = set()
        for p in sorted(safe, key=lambda x: -float(x.get("score", 0.0))):
            drop_id = p.get("drop_id")
            keeper_id = p.get("keeper_id")
            if drop_id in already_dropped or keeper_id in already_dropped:
                continue
            repo.merge_entities(keeper_id, drop_id)
            already_dropped.add(drop_id)
            applied += 1
        out["applied"] = applied
        # bucket skip counts so the JSON is easy to grep / chart
        skip_counts: dict[str, int] = {}
        for s in skipped:
            skip_counts[s["reason"]] = skip_counts.get(s["reason"], 0) + 1
        out["skipped"] = skipped
        out["skipped_counts"] = skip_counts
    else:
        out["applied"] = 0

    typer.echo(orjson.dumps(out).decode())
