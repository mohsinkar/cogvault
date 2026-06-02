"""Pure data-access helpers for the read-only dashboard.

Every function returns a JSON-serializable structure (dict / list of dicts).
SQLite connections are opened in read-only URI mode so we never block an
ingest job that holds the write lock.
"""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

from cogvault.paths import brain_home, jobs_dir, vault_dir
from cogvault.storage.registry import Registry
from cogvault.version import SCHEMA_VERSION, __version__


def _vault_registered(name: str) -> bool:
    """Return True if ``name`` is in the registry (defense against URL trickery)."""
    try:
        reg = Registry.load()
        return any(v.get("name") == name for v in reg.vaults())
    except Exception:  # noqa: BLE001
        return False


class VaultNotFoundError(Exception):
    pass


def _ro_conn(db_path: Path) -> sqlite3.Connection:
    """Open a read-only SQLite connection. Caller is responsible for closing."""
    uri = f"file:{db_path.as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=2.0)
    conn.row_factory = sqlite3.Row
    return conn


def get_version() -> dict:
    return {
        "version": __version__,
        "schema": SCHEMA_VERSION,
        "brain_home": str(brain_home()),
    }


def _safe_count(conn: sqlite3.Connection, sql: str) -> int:
    try:
        row = conn.execute(sql).fetchone()
        if row is None:
            return 0
        return int(row[0] or 0)
    except sqlite3.Error:
        return 0


def get_vaults() -> list[dict]:
    reg = Registry.load()
    out: list[dict] = []
    for v in reg.vaults():
        name = v["name"]
        vd = vault_dir(name)
        db_path = vd / ".cogvault" / "db.sqlite"
        graph_path = vd / ".cogvault" / "graph.json"
        entry = {
            **v,
            "chunk_count": 0,
            "entity_count": 0,
            "edge_count": 0,
            "source_count": 0,
            "last_ingest_at": None,
            "graph_node_count": 0,
            "graph_edge_count": 0,
        }
        if db_path.exists():
            try:
                conn = _ro_conn(db_path)
                try:
                    entry["chunk_count"] = _safe_count(
                        conn, "SELECT COUNT(*) FROM chunks WHERE valid_to IS NULL"
                    )
                    entry["entity_count"] = _safe_count(
                        conn, "SELECT COUNT(*) FROM entities WHERE valid_to IS NULL"
                    )
                    entry["edge_count"] = _safe_count(
                        conn, "SELECT COUNT(*) FROM edges WHERE valid_to IS NULL"
                    )
                    entry["source_count"] = _safe_count(
                        conn, "SELECT COUNT(*) FROM sources WHERE valid_to IS NULL"
                    )
                    try:
                        row = conn.execute(
                            "SELECT MAX(ingested_at) FROM sources WHERE valid_to IS NULL"
                        ).fetchone()
                        entry["last_ingest_at"] = row[0] if row else None
                    except sqlite3.Error:
                        pass
                finally:
                    conn.close()
            except sqlite3.Error:
                pass
        if graph_path.exists():
            try:
                g = json.loads(graph_path.read_text(encoding="utf-8"))
                entry["graph_node_count"] = len(g.get("nodes", []) or [])
                entry["graph_edge_count"] = len(g.get("edges", []) or [])
            except (OSError, json.JSONDecodeError):
                pass
        out.append(entry)
    return out


def _tail_last_event(progress_path: Path) -> dict | None:
    """Cheaply read the last JSON event from a progress.jsonl by tailing ~4 KB."""
    try:
        size = progress_path.stat().st_size
    except OSError:
        return None
    if size <= 0:
        return None
    try:
        with open(progress_path, "rb") as f:
            f.seek(max(0, size - 4096))
            chunk = f.read().decode("utf-8", errors="replace")
    except OSError:
        return None
    lines = [ln for ln in chunk.splitlines() if ln.strip()]
    if not lines:
        return None
    try:
        return json.loads(lines[-1])
    except json.JSONDecodeError:
        return None


def get_jobs(limit: int = 50) -> list[dict]:
    jd = jobs_dir()
    if not jd.exists():
        return []
    rows: list[dict] = []
    for d in jd.iterdir():
        if not d.is_dir():
            continue
        state_file = d / "state.json"
        if not state_file.exists():
            continue
        try:
            data = json.loads(state_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        data["id"] = d.name
        # Attach spec for context (cheap, small file).
        spec_file = d / "spec.json"
        if spec_file.exists():
            try:
                data["spec"] = json.loads(spec_file.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                data["spec"] = None
        else:
            data.setdefault("spec", None)
        data["last_progress_event"] = _tail_last_event(d / "progress.jsonl")
        rows.append(data)
    rows.sort(key=lambda r: r.get("updated_at") or "", reverse=True)
    return rows[:limit]


def get_job(job_id: str, tail_n: int = 100) -> dict | None:
    d = jobs_dir() / job_id
    if not d.exists() or not d.is_dir():
        return None
    state_file = d / "state.json"
    if not state_file.exists():
        return None
    try:
        state = json.loads(state_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    state["id"] = job_id
    spec_file = d / "spec.json"
    if spec_file.exists():
        try:
            state["spec"] = json.loads(spec_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            state["spec"] = None
    events: list[dict] = []
    pj = d / "progress.jsonl"
    if pj.exists():
        try:
            text = pj.read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
        for line in [ln for ln in text.splitlines() if ln.strip()][-tail_n:]:
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    state["events"] = events
    return state


def _split_aliases(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [a.strip() for a in raw.split(",") if a.strip()]


def get_vault_entities(
    vault_name: str,
    kind: str | None = None,
    search: str | None = None,
    limit: int = 200,
    offset: int = 0,
) -> dict:
    """Return entities in a vault with degree (incoming+outgoing edge count).

    Filtered by exact kind (case-insensitive) if ``kind`` is set; substring
    match on canonical OR any alias if ``search`` is set (case-insensitive).
    Sorted by degree desc, then canonical asc.
    """
    if not _vault_registered(vault_name):
        raise VaultNotFoundError(vault_name)
    limit = max(1, min(int(limit or 200), 1000))
    offset = max(0, int(offset or 0))
    db = vault_dir(vault_name) / ".cogvault" / "db.sqlite"
    out: dict = {
        "vault": vault_name,
        "entities": [],
        "total": 0,
        "limit": limit,
        "offset": offset,
        "kinds": [],
    }
    if not db.exists():
        return out
    conn = _ro_conn(db)
    try:
        # Aggregate degrees in one pass.
        degree: dict[int, int] = {}
        try:
            for row in conn.execute(
                "SELECT src_entity_id AS eid, COUNT(*) AS c FROM edges "
                "WHERE valid_to IS NULL GROUP BY src_entity_id"
            ):
                degree[row["eid"]] = degree.get(row["eid"], 0) + (row["c"] or 0)
            for row in conn.execute(
                "SELECT dst_entity_id AS eid, COUNT(*) AS c FROM edges "
                "WHERE valid_to IS NULL GROUP BY dst_entity_id"
            ):
                degree[row["eid"]] = degree.get(row["eid"], 0) + (row["c"] or 0)
        except sqlite3.Error:
            pass

        # Kind aggregate counts.
        kinds_agg: list[dict] = []
        try:
            for row in conn.execute(
                "SELECT kind, COUNT(*) AS c FROM entities WHERE valid_to IS NULL "
                "GROUP BY kind ORDER BY c DESC"
            ):
                kinds_agg.append({"kind": row["kind"], "count": int(row["c"] or 0)})
        except sqlite3.Error:
            pass
        out["kinds"] = kinds_agg

        # Fetch all live entities (vaults <= ~50k entities target; in-memory
        # filter+sort is fine and avoids fragile SQL LIKE escaping).
        rows: list[dict] = []
        try:
            for row in conn.execute(
                "SELECT id, kind, canonical, aliases, first_seen FROM entities "
                "WHERE valid_to IS NULL"
            ):
                rows.append(dict(row))
        except sqlite3.Error:
            rows = []
    finally:
        conn.close()

    needle = (search or "").strip().lower()
    kfilter = (kind or "").strip().lower()
    filtered: list[dict] = []
    for r in rows:
        if kfilter and (r.get("kind") or "").lower() != kfilter:
            continue
        aliases = _split_aliases(r.get("aliases"))
        if needle:
            hay = (r.get("canonical") or "").lower()
            if needle not in hay and not any(needle in a.lower() for a in aliases):
                continue
        eid = int(r["id"])
        filtered.append(
            {
                "id": eid,
                "kind": r.get("kind"),
                "canonical": r.get("canonical"),
                "aliases": aliases,
                "first_seen": r.get("first_seen"),
                "degree": int(degree.get(eid, 0)),
            }
        )

    filtered.sort(key=lambda e: (-e["degree"], (e["canonical"] or "").lower()))
    out["total"] = len(filtered)
    out["entities"] = filtered[offset : offset + limit]
    return out


def get_entity_evidence(vault_name: str, entity_id: int, limit: int = 20) -> dict:
    """Return entity row, edges touching it, and distinct evidence chunks."""
    if not _vault_registered(vault_name):
        raise VaultNotFoundError(vault_name)
    limit = max(1, min(int(limit or 20), 200))
    entity_id = int(entity_id)
    db = vault_dir(vault_name) / ".cogvault" / "db.sqlite"
    out: dict = {
        "vault": vault_name,
        "entity": None,
        "edges": [],
        "chunks": [],
    }
    if not db.exists():
        return out
    conn = _ro_conn(db)
    try:
        ent_row = conn.execute(
            "SELECT id, kind, canonical, aliases, first_seen FROM entities "
            "WHERE id=? AND valid_to IS NULL",
            (entity_id,),
        ).fetchone()
        if ent_row is None:
            return out
        out["entity"] = {
            "id": int(ent_row["id"]),
            "kind": ent_row["kind"],
            "canonical": ent_row["canonical"],
            "aliases": _split_aliases(ent_row["aliases"]),
            "first_seen": ent_row["first_seen"],
        }

        edge_rows = list(
            conn.execute(
                "SELECT e.id, e.src_entity_id, e.dst_entity_id, e.kind, "
                "       e.evidence_chunk_id, e.valid_from, "
                "       s.canonical AS src_canonical, s.kind AS src_kind, "
                "       d.canonical AS dst_canonical, d.kind AS dst_kind "
                "FROM edges e "
                "LEFT JOIN entities s ON s.id = e.src_entity_id "
                "LEFT JOIN entities d ON d.id = e.dst_entity_id "
                "WHERE (e.src_entity_id=? OR e.dst_entity_id=?) "
                "  AND e.valid_to IS NULL "
                "ORDER BY e.id DESC LIMIT ?",
                (entity_id, entity_id, limit),
            )
        )
        edges: list[dict] = []
        chunk_ids: list[int] = []
        for r in edge_rows:
            edges.append(
                {
                    "id": int(r["id"]),
                    "src_entity_id": int(r["src_entity_id"]),
                    "dst_entity_id": int(r["dst_entity_id"]),
                    "src_canonical": r["src_canonical"],
                    "dst_canonical": r["dst_canonical"],
                    "src_kind": r["src_kind"],
                    "dst_kind": r["dst_kind"],
                    "kind": r["kind"],
                    "evidence_chunk_id": r["evidence_chunk_id"],
                    "valid_from": r["valid_from"],
                }
            )
            if r["evidence_chunk_id"] is not None:
                cid = int(r["evidence_chunk_id"])
                if cid not in chunk_ids:
                    chunk_ids.append(cid)
        out["edges"] = edges

        if chunk_ids:
            placeholders = ",".join("?" * len(chunk_ids))
            chunk_rows = list(
                conn.execute(
                    "SELECT c.id, c.source_id, c.text, c.section_path, "
                    "       c.line_start, c.line_end, s.path AS source_path "
                    f"FROM chunks c LEFT JOIN sources s ON s.id = c.source_id "
                    f"WHERE c.id IN ({placeholders}) AND c.valid_to IS NULL",
                    chunk_ids,
                )
            )
            by_id = {int(r["id"]): r for r in chunk_rows}
            out["chunks"] = [
                {
                    "id": int(by_id[cid]["id"]),
                    "source_id": int(by_id[cid]["source_id"])
                    if by_id[cid]["source_id"] is not None
                    else None,
                    "source_path": by_id[cid]["source_path"],
                    "section_path": by_id[cid]["section_path"],
                    "line_start": by_id[cid]["line_start"],
                    "line_end": by_id[cid]["line_end"],
                    "text": by_id[cid]["text"],
                }
                for cid in chunk_ids
                if cid in by_id
            ]
    finally:
        conn.close()
    return out


def get_vault_graph(vault_name: str) -> dict:
    """Return the graph.json contents (vault, nodes, edges, stats).

    Returns an empty graph (with the vault name) if the snapshot file does
    not yet exist or fails to parse.
    """
    if not _vault_registered(vault_name):
        raise VaultNotFoundError(vault_name)
    graph_path = vault_dir(vault_name) / ".cogvault" / "graph.json"
    empty = {
        "vault": vault_name,
        "nodes": [],
        "edges": [],
        "stats": {"node_count": 0, "edge_count": 0},
    }
    if not graph_path.exists():
        return empty
    try:
        data = json.loads(graph_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return empty
    # Make sure the canonical shape is present so the frontend doesn't have
    # to defensively check every key.
    data.setdefault("vault", vault_name)
    data.setdefault("nodes", [])
    data.setdefault("edges", [])
    nodes = data.get("nodes") or []
    edges = data.get("edges") or []
    stats = data.get("stats") or {}
    if "node_count" not in stats:
        stats["node_count"] = len(nodes)
    if "edge_count" not in stats:
        stats["edge_count"] = len(edges)
    data["stats"] = stats
    return data


def run_query(
    vault_name: str,
    question: str,
    mode: str = "hybrid",
    k: int = 12,
) -> dict:
    """Execute a retrieval query (read-only). Returns top-k chunks + meta.

    Vector / hybrid modes require the optional ``fastembed`` extra. If it
    isn't installed the call falls back to FTS-only and includes a
    ``fallback`` field explaining why.
    """
    if not _vault_registered(vault_name):
        raise VaultNotFoundError(vault_name)
    question = (question or "").strip()
    if not question:
        return {
            "vault": vault_name,
            "mode": mode,
            "requested_mode": mode,
            "results": [],
            "elapsed_ms": 0,
            "fallback": None,
            "error": "empty question",
        }
    k = max(1, min(int(k or 12), 100))
    requested_mode = (mode or "hybrid").lower()
    if requested_mode not in ("fts", "vector", "graph", "hybrid"):
        requested_mode = "hybrid"

    vd = vault_dir(vault_name)
    db = vd / ".cogvault" / "db.sqlite"
    lance = vd / ".cogvault" / "lance"

    out: dict = {
        "vault": vault_name,
        "mode": requested_mode,
        "requested_mode": requested_mode,
        "results": [],
        "elapsed_ms": 0,
        "fallback": None,
    }
    if not db.exists():
        out["error"] = "vault has no database yet"
        return out

    started = time.perf_counter()
    try:
        from cogvault.config import load_vault_config
        from cogvault.retrieval.fts import fts_search
        from cogvault.retrieval.graph_walk import (
            graph_walk,
            seed_entity_ids_from_text,
        )
        from cogvault.retrieval.hybrid import fuse
        from cogvault.retrieval.vector import vector_search

        cfg = load_vault_config(vault_name)
        rcfg = cfg.get("retrieval", {})

        def _embed(text: str):
            from cogvault.ingest.embedder import Embedder

            model = cfg.get("ingest", {}).get("embed_model", "BAAI/bge-small-en-v1.5")
            e = Embedder(model)
            return e.embed([text])[0]

        effective_mode = requested_mode
        results: list[dict] = []

        if requested_mode == "fts":
            results = fts_search(db, question, k=k)
        elif requested_mode == "graph":
            seeds = seed_entity_ids_from_text(db, question)
            results = graph_walk(db, seeds, hops=1, k=k)
        elif requested_mode == "vector":
            try:
                vec = _embed(question)
                results = vector_search(db, lance, vec, k=k)
            except Exception as exc:  # noqa: BLE001
                effective_mode = "fts"
                out["fallback"] = f"vector unavailable ({exc.__class__.__name__}); fell back to fts"
                results = fts_search(db, question, k=k)
        else:  # hybrid
            rankings: dict[str, list[dict]] = {}
            try:
                vec = _embed(question)
                rankings["vector"] = vector_search(db, lance, vec, k=k)
            except Exception as exc:  # noqa: BLE001
                out["fallback"] = (
                    f"vector unavailable ({exc.__class__.__name__}); hybrid degraded to fts+graph"
                )
            rankings["fts"] = fts_search(db, question, k=k)
            seeds = seed_entity_ids_from_text(db, question)
            if seeds:
                rankings["graph"] = graph_walk(db, seeds, hops=1, k=k)
            if "vector" not in rankings and len(rankings) == 1 and "fts" in rankings:
                # Skip fuse for a single ranking source -- saves work and
                # preserves bm25 ordering 1:1.
                results = rankings["fts"][:k]
                effective_mode = "fts"
            else:
                weights = rcfg.get(
                    "hybrid_weights",
                    {"vector": 0.55, "fts": 0.35, "graph": 0.10},
                )
                results = fuse(rankings, weights, k=k)

        out["mode"] = effective_mode
        out["results"] = [
            {
                "chunk_id": int(r["chunk_id"]),
                "source_id": int(r["source_id"]) if r.get("source_id") is not None else None,
                "score": float(r.get("fused_score", r.get("score", 0.0))),
                "text": r.get("text", ""),
            }
            for r in results
        ]
        # Enrich with source path for display.
        if out["results"]:
            ids = sorted({r["source_id"] for r in out["results"] if r["source_id"] is not None})
            if ids:
                conn = _ro_conn(db)
                try:
                    placeholders = ",".join("?" * len(ids))
                    rows = conn.execute(
                        f"SELECT id, path FROM sources WHERE id IN ({placeholders})",
                        ids,
                    ).fetchall()
                    path_map = {int(r["id"]): r["path"] for r in rows}
                finally:
                    conn.close()
                for r in out["results"]:
                    if r["source_id"] is not None:
                        r["source_path"] = path_map.get(r["source_id"])
    except Exception as exc:  # noqa: BLE001 - never crash the dashboard loop
        out["error"] = f"{exc.__class__.__name__}: {exc}"
    finally:
        out["elapsed_ms"] = int((time.perf_counter() - started) * 1000)
    return out


def get_doctor() -> list[dict]:
    """Run all doctor checks and return list of plain dicts."""
    from cogvault.doctor.checks import ALL_CHECKS

    results: list[dict] = []
    for check in ALL_CHECKS:
        try:
            r = check()
            results.append(
                {
                    "name": r.name,
                    "status": r.status,
                    "detail": r.detail,
                    "fix_hint": r.fix_hint,
                }
            )
        except Exception as exc:  # noqa: BLE001 - doctor must never crash dashboard
            results.append(
                {
                    "name": getattr(check, "__name__", "unknown"),
                    "status": "fail",
                    "detail": str(exc),
                    "fix_hint": None,
                }
            )
    return results
