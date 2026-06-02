import os
from concurrent.futures import ThreadPoolExecutor, as_completed

import orjson
import typer

from cogvault.paths import vault_dir
from cogvault.runners.dispatch import build_request
from cogvault.runners.pool import RunnerPool
from cogvault.runners.script_runner import ScriptRunner
from cogvault.storage.registry import Registry
from cogvault.storage.sqlite_repo import VaultRepo

# v0.1.3 #5j: the runner pool can return entity/edge dicts in either the
# ScriptRunner shape (canonical / kind in {person,org,date} / src_id / dst_id /
# kind) or the LLM-runner shape (canonical_name / kind in the entity_set_v1
# enum / pair_idx / edge_type). Pre-v0.1.3 the persistence layer only read the
# script shape, so claude-cli output was silently dropped. The two helpers
# below normalize at the boundary between RunnerResult and SQLite persistence.

# Map every kind we accept to the canonical cogvault kind. Both ScriptRunner
# and entity_set_v1.schema.json vocabularies fold in here.
_KIND_ALIASES = {
    "org": "org",
    "organization": "org",
    "company": "org",
    "person": "person",
    "people": "person",
    "project": "project",
    "location": "location",
    "place": "location",
    "date": "date",
    "document": "document",
    "concept": "concept",
    "event": "event",
    "product": "product",
    "technology": "technology",
    "system": "system",
}


def _normalize_entity(raw: dict) -> dict | None:
    """Accept either ScriptRunner or LLM-runner entity shape.

    Returns the canonical cogvault shape (with ``canonical`` / ``kind``) or
    ``None`` when the input is unusable (missing/empty canonical, too short).
    Carries ``chunk_indices`` / ``confidence`` / ``attributes`` through for
    callers that want the extra provenance fields.
    """
    if not isinstance(raw, dict):
        return None
    canonical = raw.get("canonical") or raw.get("canonical_name")
    if not canonical or not isinstance(canonical, str):
        return None
    canonical = canonical.strip()
    if not canonical or len(canonical) < 2:
        return None
    kind_raw = (raw.get("kind") or "").lower().strip()
    kind = _KIND_ALIASES.get(kind_raw, kind_raw or "concept")
    aliases = raw.get("aliases") or []
    return {
        "kind": kind,
        "canonical": canonical,
        "aliases": aliases,
        "chunk_indices": raw.get("chunk_indices") or [],
        "confidence": raw.get("confidence"),
        "attributes": raw.get("attributes") or {},
    }


def _normalize_edge(raw: dict, ent_with_ids: list[dict]) -> dict | None:
    """Accept either ScriptRunner or LLM-runner edge shape.

    Script form: ``{"src_id": int, "dst_id": int, "kind": str}``.
    LLM form (edge_set_v1): ``{"pair_idx": int, "edge_type": str}`` -- the
    pair index points back into the entity-pair list the caller built from
    ``ent_with_ids`` (lexicographic i<j enumeration, matching how the
    persona prompt is rendered).

    Returns the canonical cogvault edge shape or ``None`` if unresolvable.
    """
    if not isinstance(raw, dict):
        return None
    kind = raw.get("kind") or raw.get("edge_type")
    if not kind or not isinstance(kind, str):
        return None
    kind = kind.strip()
    if not kind:
        return None

    src = raw.get("src_id")
    dst = raw.get("dst_id")
    if src is None or dst is None:
        # LLM form: resolve pair_idx -> (src, dst) via the same i<j
        # enumeration the persona prompt would have used.
        pair_idx = raw.get("pair_idx")
        if pair_idx is None:
            return None
        try:
            pair_idx = int(pair_idx)
        except (TypeError, ValueError):
            return None
        pairs: list[tuple[int, int]] = []
        n = len(ent_with_ids)
        for i in range(n):
            for j in range(i + 1, n):
                pairs.append((ent_with_ids[i]["id"], ent_with_ids[j]["id"]))
        if pair_idx < 0 or pair_idx >= len(pairs):
            return None
        src, dst = pairs[pair_idx]

    return {"src_id": src, "dst_id": dst, "kind": kind}


def _make_pool(script_only: bool = False) -> RunnerPool:
    if script_only:
        return RunnerPool([ScriptRunner()])
    from cogvault.runners.claude_cli import ClaudeCliRunner
    from cogvault.runners.codex_cli import CodexCliRunner

    runners = [ClaudeCliRunner(), CodexCliRunner(), ScriptRunner()]
    return RunnerPool(runners)


def _resolve_workers(workers: int) -> int:
    """Resolve the Lane 2 concurrency level.

    Precedence: explicit positive ``workers`` arg > ``COGVAULT_LANE2_WORKERS`` env >
    ``min(8, cpu_count)``. Lane 2 LLM calls are subprocess I/O (the GIL is
    released across ``subprocess.run``), so a handful of concurrent workers
    turns the per-chunk latency into wall-clock throughput. Capped at 8 to
    avoid spawning more concurrent ``claude`` processes than a laptop tolerates.
    """
    if workers and workers > 0:
        return workers
    env = os.environ.get("COGVAULT_LANE2_WORKERS")
    if env:
        try:
            v = int(env)
            if v > 0:
                return v
        except ValueError:
            pass
    return max(1, min(8, os.cpu_count() or 4))


def _structured_runner_available(pool: RunnerPool) -> bool:
    """True if a schema-aware LLM runner (claude) is available in the pool.

    Multi-chunk batching relies on the runner returning ``chunk_indices`` to
    map each entity back to its source chunk. Only structured-output runners
    do that; ScriptRunner (regex) and Codex (no structured mode here) do not,
    so when no structured runner is available we fall back to per-chunk
    extraction to keep provenance exact.
    """
    for r in pool.runners:
        if getattr(r, "supports_structured_output_mode", False):
            try:
                if r.available():
                    return True
            except Exception:
                continue
    return False


# A pragmatic edge-type vocabulary the edge_inferrer persona's prompt lists for
# Claude. Mirrors personas/edge_types.yaml in the parent project but kept terse
# here to keep the cogvault package self-contained (no YAML dependency).
_EDGE_TYPES: list[tuple[str, str]] = [
    ("works-at", "Person is employed by an organization."),
    ("member-of", "Person belongs to a team, group, project, or organization."),
    ("leads", "Person directs an organization, project, or system."),
    ("uses", "Project or system uses a technology."),
    ("depends-on", "System or technology has a hard dependency on another."),
    ("integrates-with", "Two systems exchange data or call each other's APIs."),
    ("mentions", "Weak link -- entity is referenced by another."),
    ("located-at", "Organization or person is geographically based at a location."),
    ("contributed-to", "Person contributed work to a project."),
    ("worked-with", "Person collaborated with another person."),
    ("founded", "Person founded an organization or originated a project."),
    ("owns", "Organization owns / is customer of a system or project."),
    ("authored", "Person authored a document, spec, or artifact."),
    ("manages", "Person or org manages a project / system."),
    ("reports-to", "Person reports to another person."),
    ("part-of", "Sub-component of a larger entity."),
    ("replaces", "Newer entity supersedes an older one."),
]


def _render_edge_types_block() -> str:
    return "\n".join(f"- {n}: {d}" for n, d in _EDGE_TYPES)


def _render_pairs_block(ent_with_ids: list[dict], chunk_text: str) -> str:
    """Render entity pairs in the same i<j enumeration ``_normalize_edge`` uses."""
    lines = []
    idx = 0
    n = len(ent_with_ids)
    for i in range(n):
        for j in range(i + 1, n):
            a = ent_with_ids[i]
            b = ent_with_ids[j]
            lines.append(
                f"{idx}: ({a['kind']}) {a['canonical']}  <->  ({b['kind']}) {b['canonical']}"
            )
            idx += 1
    pairs_section = "\n".join(lines) if lines else "(none)"
    return f"{pairs_section}\n\nEvidence chunk:\n{chunk_text}"


def _archetype_for_vault(vault: str) -> str:
    try:
        reg = Registry.load()
        for v in reg.vaults():
            if v.get("name") == vault:
                return v.get("archetype") or "general"
    except Exception:
        pass
    return "general"


def extract_entities_for_vault(
    vault: str,
    script_only: bool = False,
    batch_size: int = 10,
    job=None,
    workers: int = 0,
) -> dict[str, int]:
    """Extract entities + edges from all chunks in a vault.

    Reusable helper used by the `extract-entities` CLI command and the
    post-ingest chaining in `ingest` / `cogvaultctl`.

    v0.3.0 #5o -- staged, parallel pipeline (was a sequential per-chunk loop
    that also re-listed all entities/edges once per row, an O(N^2) hot path):

      1. *parallel* batched entity extraction -- ``batch_size`` chunks per LLM
         call; each entity's ``chunk_indices`` map it back to its source
         chunk(s). Falls back to per-chunk (batch=1) when no structured runner
         is present (ScriptRunner can't emit chunk_indices).
      2. *serial* SQLite upsert -- existing-entity set loaded ONCE; builds a
         chunk_id -> member-entities map.
      3. *parallel* per-chunk edge inference -- evidence_chunk_id preserved so
         graph_walk can fetch the supporting text.
      4. *serial* SQLite edge insert -- existing-edge set loaded ONCE.

    All SQLite access stays on the calling thread; only the GIL-releasing
    subprocess LLM calls run on the ThreadPoolExecutor.

    Returns a dict with keys: entities_added, entities_existing, edges_added,
    cancelled.
    """
    vd = vault_dir(vault)
    repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
    repo.init()

    pool = _make_pool(script_only=script_only)
    archetype = _archetype_for_vault(vault)
    nworkers = _resolve_workers(workers)

    entities_added = 0
    entities_existing = 0
    edges_added = 0
    cancelled = False

    def _is_cancelled() -> bool:
        return job is not None and (job.dir / "cancel.flag").exists()

    def _empty(cancelled_flag: bool) -> dict[str, int]:
        return {
            "entities_added": entities_added,
            "entities_existing": entities_existing,
            "edges_added": edges_added,
            "cancelled": cancelled_flag,
        }

    if _is_cancelled():
        return _empty(True)

    total = repo.count_chunks()
    if total == 0:
        return _empty(False)
    chunks = repo.list_chunks(limit=total, offset=0)
    chunk_text = {c["id"]: c.get("text", "") for c in chunks}

    # Batch only when a structured runner (claude) is available to provide
    # chunk_indices; otherwise per-chunk keeps regex provenance exact.
    use_batching = (not script_only) and _structured_runner_available(pool)
    extract_batch = max(1, batch_size) if use_batching else 1
    batches = [chunks[i : i + extract_batch] for i in range(0, len(chunks), extract_batch)]

    # ---- Stage 1: parallel batched entity extraction --------------------
    def _extract_one(batch: list[dict]):
        texts = [c.get("text", "") for c in batch]
        block = "\n\n".join(f"## Chunk {i}\n{t}" for i, t in enumerate(texts))
        src_path = (batch[0].get("source_path") or "") if batch else ""
        document_title = src_path.replace("\\", "/").rsplit("/", 1)[-1] or "unknown"
        req = build_request(
            "entity_extractor",
            {
                # ScriptRunner reads raw ``text``; for a single-chunk batch that
                # is the chunk, otherwise the whole block.
                "text": texts[0] if len(texts) == 1 else block,
                "vault_name": vault,
                "archetype": archetype,
                "document_title": document_title,
                "chunks_block": block,
            },
        )
        res = pool.invoke(req)
        ents = (res.output or {}).get("entities", []) if not res.error else []
        return batch, ents

    extraction_results: list[tuple[list[dict], list]] = []
    with ThreadPoolExecutor(max_workers=nworkers) as ex:
        futs = {ex.submit(_extract_one, b): b for b in batches}
        for fut in as_completed(futs):
            if _is_cancelled():
                cancelled = True
                for f in futs:
                    f.cancel()
                break
            try:
                extraction_results.append(fut.result())
            except Exception:
                extraction_results.append((futs[fut], []))
    if cancelled:
        return _empty(True)

    # ---- Stage 2: serial upsert + chunk membership ----------------------
    existing_kc = {(e["kind"], e["canonical"]) for e in repo.list_entities()}
    # chunk_id -> {entity_id: {"id","kind","canonical"}} (dedup per chunk,
    # stable insertion order so pair enumeration matches edge normalization).
    chunk_members: dict[int, dict[int, dict]] = {}

    for batch, raw_entities in extraction_results:
        pos_to_chunk = {i: batch[i]["id"] for i in range(len(batch))}
        for raw in raw_entities:
            e = _normalize_entity(raw)
            if e is None:
                continue
            kind, canonical, aliases = e["kind"], e["canonical"], e["aliases"]
            eid = repo.upsert_entity(kind, canonical, aliases)
            # upsert_entity returns -1 for degenerate canonicals.
            if eid is None or eid < 0:
                continue
            if (kind, canonical) in existing_kc:
                entities_existing += 1
            else:
                entities_added += 1
                existing_kc.add((kind, canonical))
            ent_with_id = {"id": eid, "kind": kind, "canonical": canonical}
            idxs = [
                i
                for i in (e.get("chunk_indices") or [])
                if isinstance(i, int) and i in pos_to_chunk
            ]
            # No usable provenance (regex runner / missing field): attribute to
            # every chunk in the batch. For a single-chunk batch that's exact.
            target_chunks = [pos_to_chunk[i] for i in idxs] if idxs else list(pos_to_chunk.values())
            for cid in target_chunks:
                chunk_members.setdefault(cid, {})[eid] = ent_with_id

    # ---- Stage 3: parallel per-chunk edge inference ---------------------
    edge_jobs = [
        (cid, list(members.values())) for cid, members in chunk_members.items() if len(members) >= 2
    ]

    def _infer_one(cid: int, ents_list: list[dict]):
        req = build_request(
            "edge_inferrer",
            {
                "vault_name": vault,
                "edge_types_block": _render_edge_types_block(),
                "pairs_block": _render_pairs_block(ents_list, chunk_text.get(cid, "")),
                "text": chunk_text.get(cid, ""),
                "entities": ents_list,
            },
        )
        res = pool.invoke(req)
        edges = (res.output or {}).get("edges", []) if not res.error else []
        return cid, ents_list, edges

    edge_results: list[tuple[int, list[dict], list]] = []
    if edge_jobs and not _is_cancelled():
        with ThreadPoolExecutor(max_workers=nworkers) as ex:
            futs = {ex.submit(_infer_one, cid, el): cid for cid, el in edge_jobs}
            for fut in as_completed(futs):
                if _is_cancelled():
                    cancelled = True
                    for f in futs:
                        f.cancel()
                    break
                try:
                    edge_results.append(fut.result())
                except Exception:
                    pass

    # ---- Stage 4: serial edge insert ------------------------------------
    existing_edge_ids = {
        (x["src_entity_id"], x["dst_entity_id"], x["kind"]) for x in repo.list_edges()
    }
    for cid, ents_list, raw_edges in edge_results:
        for raw in raw_edges:
            ed = _normalize_edge(raw, ents_list)
            if ed is None:
                continue
            src, dst, kind = ed["src_id"], ed["dst_id"], ed["kind"]
            repo.insert_edge(src, dst, kind, evidence_chunk_id=cid)
            if (src, dst, kind) not in existing_edge_ids:
                edges_added += 1
                existing_edge_ids.add((src, dst, kind))

    return _empty(cancelled)


def extract_entities(
    vault: str = typer.Option(..., "--vault"),
    batch_size: int = typer.Option(10, "--batch-size"),
    script_only: bool = typer.Option(False, "--script-only"),
    workers: int = typer.Option(0, "--workers"),
):
    """Extract entities + edges from all chunks via Lane 2 runner pool."""
    summary = extract_entities_for_vault(
        vault, script_only=script_only, batch_size=batch_size, workers=workers
    )
    typer.echo(orjson.dumps(summary).decode())
