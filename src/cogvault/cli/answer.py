import orjson
import typer

from cogvault.answer.generator import generate_answer
from cogvault.config import load_vault_config
from cogvault.paths import vault_dir
from cogvault.retrieval.fts import fts_search
from cogvault.retrieval.hybrid import fuse
from cogvault.retrieval.vector import vector_search
from cogvault.runners.pool import RunnerPool
from cogvault.runners.script_runner import ScriptRunner


def answer(
    question: str = typer.Argument(...),
    vault: str = typer.Option(..., "--vault"),
    k: int = typer.Option(8, "--k"),
    script_only: bool = typer.Option(False, "--script-only"),
):
    """Retrieve top-k chunks then generate an answer with citations."""
    cfg = load_vault_config(vault)
    vd = vault_dir(vault)
    db = vd / ".cogvault" / "db.sqlite"
    lance = vd / ".cogvault" / "lance"
    # use FTS-only path when script-only to avoid loading the embedder
    if script_only:
        chunks = fts_search(db, question, k=k)
    else:
        from cogvault.ingest.embedder import Embedder

        e = Embedder(cfg["ingest"]["embed_model"])
        vec = e.embed([question])[0]
        rv = vector_search(db, lance, vec, k=k)
        rf = fts_search(db, question, k=k)
        chunks = fuse({"vector": rv, "fts": rf}, cfg["retrieval"]["hybrid_weights"], k=k)

    pool = RunnerPool([ScriptRunner()]) if script_only else _default_pool()
    result = generate_answer(question, chunks, pool)
    typer.echo(orjson.dumps(result).decode())


def _default_pool() -> RunnerPool:
    from cogvault.runners.claude_cli import ClaudeCliRunner
    from cogvault.runners.codex_cli import CodexCliRunner

    return RunnerPool([ClaudeCliRunner(), CodexCliRunner(), ScriptRunner()])
