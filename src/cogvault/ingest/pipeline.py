from pathlib import Path

from cogvault.config import load_vault_config
from cogvault.ingest.chunker import ChunkConfig, chunk_text
from cogvault.ingest.embedder import Embedder
from cogvault.ingest.parsers import parse_file
from cogvault.ingest.walker import content_hash, walk
from cogvault.jobs.progress import ProgressWriter
from cogvault.paths import vault_dir
from cogvault.storage.lance_repo import LanceRepo
from cogvault.storage.sqlite_repo import VaultRepo


def _worker_parse_chunk(args):
    """Top-level picklable worker: read + hash + parse + chunk one file."""
    path_str, target_tokens, overlap_tokens = args
    path = Path(path_str)
    h = content_hash(path)
    parsed = parse_file(path)
    if not parsed:
        return {"path": str(path), "hash": h, "error": "unsupported"}
    chunks = chunk_text(parsed.text, ChunkConfig(target_tokens, overlap_tokens))
    return {
        "path": str(path),
        "hash": h,
        "format": parsed.format,
        "bytes": path.stat().st_size,
        "chunks": [{"seq": c.seq, "text": c.text, "tokens": c.token_count} for c in chunks],
    }


def _ingest_serial(files, repo, lance, embedder, icfg, pw, job=None):
    stats = {"ingested": 0, "skipped": 0, "failed": [], "cancelled": False}
    total = len(files)
    for idx, fp in enumerate(files):
        if job is not None and (job.dir / "cancel.flag").exists():
            stats["cancelled"] = True
            if pw:
                pw.emit(stage="cancelled", done=idx, total=total)
            break
        try:
            h = content_hash(fp)
            if icfg["content_hash_skip"] and repo.source_by_hash(h):
                stats["skipped"] += 1
                if pw:
                    pw.emit(stage="parse", done=idx + 1, total=total, skipped=fp.name)
                continue
            parsed = parse_file(fp)
            if not parsed:
                stats["failed"].append({"path": str(fp), "reason": "unsupported"})
                continue
            sid = repo.upsert_source(str(fp), h, fp.stat().st_size, parsed.format)
            chunks = chunk_text(
                parsed.text,
                ChunkConfig(icfg["chunk_target_tokens"], icfg["chunk_overlap_tokens"]),
            )
            chunk_ids = [repo.insert_chunk(sid, c.seq, c.text, c.token_count) for c in chunks]
            vecs = embedder.embed([c.text for c in chunks])
            lance.upsert(
                [
                    {"chunk_id": cid, "source_id": sid, "vector": v}
                    for cid, v in zip(chunk_ids, vecs, strict=True)
                ]
            )
            stats["ingested"] += 1
            if pw:
                pw.emit(
                    stage="ingested",
                    done=idx + 1,
                    total=total,
                    file=fp.name,
                    chunks=len(chunks),
                )
        except Exception as e:
            stats["failed"].append({"path": str(fp), "reason": str(e)})
            if pw:
                pw.emit(stage="error", file=fp.name, error=str(e))
    return stats


def ingest_path(path: Path, vault_name: str, job=None, workers: int = 0):
    import os
    from concurrent.futures import ProcessPoolExecutor, as_completed

    cfg = load_vault_config(vault_name)
    icfg = cfg["ingest"]
    vd = vault_dir(vault_name)
    vd.mkdir(parents=True, exist_ok=True)
    (vd / "notes").mkdir(exist_ok=True)
    (vd / ".cogvault").mkdir(exist_ok=True)
    # Register the vault if it isn't already. add_vault() is idempotent
    # (no-ops on duplicate name) so callers don't have to run
    # `cogvault vault create` first -- ingest is now self-sufficient.
    from cogvault.storage.registry import Registry

    Registry.load().add_vault(vault_name, archetype="general")

    repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
    repo.init()
    embedder = Embedder(icfg["embed_model"], batch_size=icfg["embed_batch_size"])
    lance = LanceRepo(vd / ".cogvault" / "lance")
    lance.init(dim=embedder.dim)

    pw = ProgressWriter(job) if job else None
    files = list(walk(path))
    if pw:
        pw.emit(stage="walk", total=len(files), done=0)

    n_workers = workers if workers > 0 else max(1, (os.cpu_count() or 2) - 1)
    if n_workers <= 1:
        return _ingest_serial(files, repo, lance, embedder, icfg, pw, job=job)

    stats = {"ingested": 0, "skipped": 0, "failed": [], "cancelled": False}
    futures = {}
    total = len(files)
    # v0.1.2 #10: maintain a running done_counter so parallel ingest emits
    # `stage=parse done=N total=T` per future-resolution. Pre-fix only the
    # serial path produced a usable progress signal under load.
    done_counter = 0
    with ProcessPoolExecutor(max_workers=n_workers) as ex:
        for fp in files:
            futures[
                ex.submit(
                    _worker_parse_chunk,
                    (str(fp), icfg["chunk_target_tokens"], icfg["chunk_overlap_tokens"]),
                )
            ] = fp
        for fut in as_completed(futures):
            if job is not None and (job.dir / "cancel.flag").exists():
                stats["cancelled"] = True
                if pw:
                    pw.emit(stage="cancelled", done=done_counter, total=total)
                # let in-flight tasks finish; just stop committing results
                break
            fp = futures[fut]
            try:
                res = fut.result()
            except Exception as e:
                stats["failed"].append({"path": str(fp), "reason": str(e)})
                done_counter += 1
                if pw:
                    pw.emit(
                        stage="error",
                        file=fp.name,
                        error=str(e),
                        done=done_counter,
                        total=total,
                    )
                continue
            if "error" in res:
                stats["failed"].append({"path": res["path"], "reason": res["error"]})
                done_counter += 1
                if pw:
                    pw.emit(
                        stage="parse",
                        done=done_counter,
                        total=total,
                        failed=fp.name,
                    )
                continue
            if icfg["content_hash_skip"] and repo.source_by_hash(res["hash"]):
                stats["skipped"] += 1
                done_counter += 1
                if pw:
                    pw.emit(
                        stage="parse",
                        done=done_counter,
                        total=total,
                        skipped=fp.name,
                    )
                continue
            sid = repo.upsert_source(res["path"], res["hash"], res["bytes"], res["format"])
            chunk_ids = [
                repo.insert_chunk(sid, c["seq"], c["text"], c["tokens"]) for c in res["chunks"]
            ]
            vecs = embedder.embed([c["text"] for c in res["chunks"]])
            lance.upsert(
                [
                    {"chunk_id": cid, "source_id": sid, "vector": v}
                    for cid, v in zip(chunk_ids, vecs, strict=True)
                ]
            )
            stats["ingested"] += 1
            done_counter += 1
            if pw:
                pw.emit(
                    stage="ingested",
                    done=done_counter,
                    total=total,
                    file=fp.name,
                    chunks=len(res["chunks"]),
                )
    return stats
