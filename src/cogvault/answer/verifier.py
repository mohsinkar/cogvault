import re

_STOP = set(
    "the a an of and or to in for with by on at is are was were be been being it this that these those".split()
)


def _significant_tokens(claim: str) -> list[str]:
    return [
        w.lower() for w in re.findall(r"[A-Za-z]+", claim) if len(w) > 3 and w.lower() not in _STOP
    ]


def verify(claim: str, chunk_text: str, *, embedder=None, threshold: float = 0.55) -> bool:
    tokens = _significant_tokens(claim)
    chunk_lower = chunk_text.lower()
    if tokens and any(t in chunk_lower for t in tokens):
        return True
    if embedder is not None:
        import numpy as np

        v1, v2 = embedder.embed([claim, chunk_text])
        sim = float(np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-9))
        return sim >= threshold
    return False


def verify_citations(
    answer_text: str, citations: list[int], chunks_by_id: dict[int, str], embedder=None
) -> dict:
    """Returns {verified: int, unsupported: int, fraction_unsupported: float}."""
    # extract claims as sentences
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", answer_text) if s.strip()]
    verified = 0
    unsupported = 0
    for sent in sentences:
        # find any citation in the sentence
        cited_ids = [int(m.group(1)) for m in re.finditer(r"\[\^(\d+)\]", sent)]
        if not cited_ids:
            continue
        ok = False
        for cid in cited_ids:
            chunk = chunks_by_id.get(cid)
            if chunk and verify(sent, chunk, embedder=embedder):
                ok = True
                break
        if ok:
            verified += 1
        else:
            unsupported += 1
    total = verified + unsupported
    return {
        "verified": verified,
        "unsupported": unsupported,
        "fraction_unsupported": (unsupported / total) if total else 0.0,
    }
