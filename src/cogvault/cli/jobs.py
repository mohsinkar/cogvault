"""`cogvault jobs` subcommands.

Three subcommands operate over the per-job directories under
``$COGVAULT_HOME/jobs/``:

  * list   -- enumerate job dirs and emit state.json summaries as JSON
  * show   -- print one job's state.json (and optionally stream progress)
  * cancel -- drop a ``cancel.flag`` file in the job dir for the
              cooperative-cancellation path to detect (see M5.6)
"""

from __future__ import annotations

import orjson
import typer

from cogvault.paths import jobs_dir

jobs_app = typer.Typer(help="Job management commands")


@jobs_app.command("list")
def list_jobs():
    """List all jobs (id, kind, state, updated_at)."""
    jd = jobs_dir()
    if not jd.exists():
        typer.echo(orjson.dumps([]).decode())
        return
    out = []
    for d in sorted(jd.iterdir()):
        if not d.is_dir():
            continue
        state_file = d / "state.json"
        if not state_file.exists():
            continue
        data = orjson.loads(state_file.read_bytes())
        out.append(
            {
                "id": d.name,
                "kind": data.get("kind"),
                "state": data.get("state"),
                "updated_at": data.get("updated_at"),
            }
        )
    typer.echo(orjson.dumps(out).decode())


@jobs_app.command("show")
def show_job(
    job_id: str,
    follow: bool = typer.Option(False, "--follow"),
):
    """Show one job's state. With --follow, also stream progress lines."""
    jd = jobs_dir() / job_id
    if not jd.exists():
        typer.echo(orjson.dumps({"error": "job not found"}).decode())
        raise typer.Exit(code=1)
    state = orjson.loads((jd / "state.json").read_bytes())
    typer.echo(orjson.dumps(state).decode())
    if follow:
        from cogvault.jobs.progress import tail_progress

        for evt in tail_progress(job_id, follow=False):
            typer.echo(orjson.dumps(evt).decode())


@jobs_app.command("cancel")
def cancel(job_id: str):
    """Write a cancel.flag for the running worker to detect."""
    jd = jobs_dir() / job_id
    if not jd.exists():
        typer.echo(orjson.dumps({"error": "job not found"}).decode())
        raise typer.Exit(code=1)
    (jd / "cancel.flag").write_text("requested")
    typer.echo(orjson.dumps({"cancelled": job_id, "flag": "written"}).decode())
