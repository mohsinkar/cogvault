from cogvault.runners.dispatch import build_request
from cogvault.runners.pool import RunnerPool


def _render_chunks_block(chunks: list[dict]) -> str:
    """Render retrieved chunks for the answerer persona's user_template."""
    parts = []
    for c in chunks:
        cid = c.get("chunk_id")
        text = c.get("text", "")
        parts.append(f"[^{cid}]\n{text}")
    return "\n\n".join(parts) if parts else "(no chunks)"


def generate_answer(question: str, chunks: list[dict], pool: RunnerPool, *, embedder=None) -> dict:
    """Produce {answer, citations, verified} via runner pool; regenerate once if support is low."""
    req = build_request(
        "answerer",
        {
            # rendered for LLM runners
            "question": question,
            "chunks_block": _render_chunks_block(chunks),
            # raw chunks for ScriptRunner's _answer handler
            "chunks": chunks,
        },
    )
    res = pool.invoke(req)
    if res.error:
        return {
            "answer": f"error: {res.error}",
            "citations": [],
            "runner": res.runner,
            "verified": None,
        }

    from cogvault.answer.verifier import verify_citations

    chunks_by_id = {
        c.get("chunk_id"): c.get("text", "") for c in chunks if c.get("chunk_id") is not None
    }
    verdict = verify_citations(
        res.output.get("answer", ""),
        res.output.get("citations", []),
        chunks_by_id,
        embedder=embedder,
    )
    if verdict["fraction_unsupported"] > 0.3:
        # regenerate once
        res2 = pool.invoke(req)
        if not res2.error:
            res = res2
            verdict = verify_citations(
                res.output.get("answer", ""),
                res.output.get("citations", []),
                chunks_by_id,
                embedder=embedder,
            )
    return {**res.output, "runner": res.runner, "verified": verdict}
