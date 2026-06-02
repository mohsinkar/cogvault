import sys
from pathlib import Path

import orjson

from cogvault.ingest.pipeline import ingest_path
from cogvault.jobs.model import Job


def _chain_structure(vault: str, stats: dict) -> None:
    """Chain entity extraction + graph build after a successful ingest."""
    try:
        from cogvault.cli.entities import extract_entities_for_vault
        from cogvault.cli.normalize import normalize_kinds_for_vault
        from cogvault.graph.builder import build_graph

        # v0.1.2 #5h / v0.3.0: the detached job path must match the foreground
        # path -- prefer the full RunnerPool (claude > codex > script) so
        # detached ingests get LLM-quality entities, not regex noise. It used
        # to hard-code script_only=True, silently downgrading every detached
        # ingest.
        ent_stats = extract_entities_for_vault(vault, script_only=False)
        # v0.3.0 #5n: reconcile cross-kind canonical collisions before
        # snapshotting the graph.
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


def main():
    if len(sys.argv) < 3 or sys.argv[1] != "run-job":
        print("usage: cogvaultctl run-job <job-id>")
        sys.exit(2)
    job = Job.load(sys.argv[2])
    job.set_state("running")
    try:
        spec = job.spec
        if job.kind == "ingest":
            stats = ingest_path(
                Path(spec["path"]),
                spec["vault"],
                job=job,
                workers=spec.get("workers", 0),
            )
            # only chain structure if not cancelled
            if not stats.get("cancelled"):
                _chain_structure(spec["vault"], stats)
            (job.dir / "result.json").write_bytes(orjson.dumps(stats, option=orjson.OPT_INDENT_2))
            # honor cancel.flag: end-state is `cancelled`, not `done`
            if (job.dir / "cancel.flag").exists() or stats.get("cancelled"):
                job.set_state("cancelled")
            else:
                job.set_state("done")
        else:
            (job.dir / "result.json").write_bytes(
                orjson.dumps(
                    {"error": f"unknown job kind: {job.kind}"},
                    option=orjson.OPT_INDENT_2,
                )
            )
            job.set_state("failed")
            sys.exit(1)
    except Exception as e:
        (job.dir / "result.json").write_bytes(
            orjson.dumps({"error": str(e)}, option=orjson.OPT_INDENT_2)
        )
        job.set_state("failed")
        sys.exit(1)
