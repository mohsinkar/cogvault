from pathlib import Path

import orjson
import typer

from cogvault.ingest.pipeline import ingest_path
from cogvault.jobs.model import Job


def _chain_structure(vault: str, stats: dict) -> None:
    """Chain entity extraction + graph build after a successful ingest.

    Mutates `stats` in place. Best-effort: any failure is captured under
    `structure_error` so the parent ingest still reports success.

    v0.1.2 #5h: previously this forced ``script_only=True`` even when the
    claude/codex CLI was on PATH -- producing crude regex-based entities
    (all-caps file formats matched as orgs, two-capword headings matched
    as people). We now let the full RunnerPool pick the best available
    runner so users see LLM-quality extraction by default. ``cogvault
    extract-entities --script-only`` and ``cogvault reindex --scope
    entities --script-only`` remain the explicit opt-ins for
    offline / CI.
    """
    try:
        from cogvault.cli.entities import extract_entities_for_vault
        from cogvault.cli.normalize import normalize_kinds_for_vault
        from cogvault.graph.builder import build_graph

        ent_stats = extract_entities_for_vault(vault, script_only=False)
        # v0.3.0 #5n: reconcile cross-kind canonical collisions before
        # snapshotting the graph, so the GRAPH tab reflects unified kinds.
        norm_stats = normalize_kinds_for_vault(vault)
        graph = build_graph(vault)
        stats["entities_added"] = ent_stats["entities_added"]
        stats["entities_existing"] = ent_stats["entities_existing"]
        stats["edges_added"] = ent_stats["edges_added"]
        stats["kinds_normalized"] = norm_stats["groups_reconciled"]
        stats["graph"] = {
            "node_count": graph["stats"]["node_count"],
            "edge_count": graph["stats"]["edge_count"],
        }
    except Exception as e:
        stats["structure_error"] = str(e)


def ingest(
    path: Path = typer.Argument(...),
    vault: str = typer.Option(..., "--vault"),
    workers: int = typer.Option(0, "--workers"),
    detach: bool = typer.Option(False, "--detach"),
    job_id: str | None = typer.Option(None, "--job"),
):
    if not path.exists():
        typer.echo(orjson.dumps({"error": "path does not exist", "path": str(path)}).decode())
        raise typer.Exit(code=1)
    if detach:
        job = Job.create("ingest", {"path": str(path), "vault": vault, "workers": workers})
        from cogvault.jobs.detach import spawn_detached

        pid = spawn_detached(["cogvaultctl", "run-job", job.id])
        typer.echo(orjson.dumps({"job_id": job.id, "pid": pid, "state": "queued"}).decode())
        return

    job = Job.create("ingest", {"path": str(path), "vault": vault, "workers": workers})
    job.set_state("running")
    try:
        stats = ingest_path(path, vault, job=job, workers=workers)
        if (
            stats.get("ingested", 0) == 0
            and stats.get("skipped", 0) == 0
            and not stats.get("failed")
        ):
            stats["warning"] = f"no supported files found at {path}"
        _chain_structure(vault, stats)
        (job.dir / "result.json").write_bytes(orjson.dumps(stats, option=orjson.OPT_INDENT_2))
        job.set_state("done")
        typer.echo(orjson.dumps({"job_id": job.id, **stats}).decode())
    except Exception as e:
        job.set_state("failed")
        (job.dir / "result.json").write_bytes(
            orjson.dumps({"error": str(e)}, option=orjson.OPT_INDENT_2)
        )
        raise
