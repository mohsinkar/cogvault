import re
import time

from cogvault.runners.base import RunnerRequest, RunnerResult

_ARCHETYPE_RULES = [
    ("resume", "resume"),
    ("cv", "resume"),
    ("rfp", "rfp"),
    ("proposal", "proposal"),
    ("meeting", "meeting"),
    ("minutes", "meeting"),
]
_CODE_EXT = {".py", ".js", ".ts", ".tsx", ".go", ".rs", ".java"}


def _classify(input_: dict) -> dict:
    fn = (input_.get("filename") or "").lower()
    for kw, arch in _ARCHETYPE_RULES:
        if kw in fn:
            return {"archetype": arch}
    for ext in _CODE_EXT:
        if fn.endswith(ext):
            return {"archetype": "code"}
    return {"archetype": "general"}


# Use [ \t]+ rather than \s+ so person matches do not span paragraph
# breaks. Pre-fix, names like "Test Data\n\nDrag" got captured as a
# single canonical with literal newlines in it.
_PERSON_RE = re.compile(r"\b([A-Z][a-z]+(?:[ \t]+[A-Z][a-z]+){1,3})\b")
_ORG_RE = re.compile(r"\b([A-Z]{3,})\b")
_DATE_RE = re.compile(r"\b(\d{4})\b")


def _extract_entities(input_: dict) -> dict:
    text = input_.get("text", "")
    seen = {}
    for m in _PERSON_RE.finditer(text):
        canonical = m.group(1).strip()
        seen.setdefault(
            ("person", canonical), {"kind": "person", "canonical": canonical, "aliases": []}
        )
    for m in _ORG_RE.finditer(text):
        canonical = m.group(1).strip()
        seen.setdefault(("org", canonical), {"kind": "org", "canonical": canonical, "aliases": []})
    for m in _DATE_RE.finditer(text):
        canonical = m.group(1)
        seen.setdefault(
            ("date", canonical), {"kind": "date", "canonical": canonical, "aliases": []}
        )
    return {"entities": list(seen.values())}


def _infer_edges(input_: dict) -> dict:
    text = input_.get("text", "")
    ents = input_.get("entities", [])
    positions = []
    lt = text.lower()
    for e in ents:
        idx = lt.find(e.get("canonical", "").lower())
        if idx >= 0:
            positions.append((idx, e))
    positions.sort(key=lambda x: x[0])
    edges = []
    for i, (pos_a, ea) in enumerate(positions):
        for pos_b, eb in positions[i + 1 :]:
            if pos_b - pos_a > 200:
                break
            if ea.get("id") is None or eb.get("id") is None:
                continue
            edges.append(
                {
                    "src_id": ea["id"],
                    "dst_id": eb["id"],
                    "kind": "co-occurs",
                    "evidence_text": text[pos_a : pos_b + len(eb.get("canonical", ""))],
                }
            )
            if len(edges) >= 50:
                return {"edges": edges}
    return {"edges": edges}


def _answer(input_: dict) -> dict:
    input_.get("question", "")
    chunks = input_.get("chunks", [])
    if not chunks:
        return {"answer": "I don't have information to answer that.", "citations": []}
    parts = []
    cites = []
    for c in chunks[:3]:
        cid = c.get("chunk_id")
        text = c.get("text", "")[:200]
        parts.append(f"{text} [^{cid}]")
        cites.append(cid)
    answer = " ".join(parts)
    return {"answer": answer, "citations": cites}


def _ratio(a: str, b: str) -> float:
    from difflib import SequenceMatcher

    return SequenceMatcher(None, a, b).ratio()


def _dedup_proposer(input_: dict) -> dict:
    """Propose merge pairs based on canonical-name similarity.

    Rules: same kind required; propose if one is a substring of the other,
    or SequenceMatcher ratio >= 0.85. Score is 1.0 for exact-equal
    (case-insensitive) and the raw ratio otherwise.
    """
    ents = input_.get("entities", [])
    proposals: list[dict] = []
    n = len(ents)
    for i in range(n):
        a = ents[i]
        for j in range(i + 1, n):
            b = ents[j]
            if a.get("kind") != b.get("kind"):
                continue
            an = (a.get("canonical") or "").lower()
            bn = (b.get("canonical") or "").lower()
            if not an or not bn:
                continue
            r = _ratio(an, bn)
            substr = an in bn or bn in an
            if substr or r >= 0.85:
                proposals.append(
                    {
                        "keeper_id": a["id"],
                        "drop_id": b["id"],
                        "score": 1.0 if an == bn else r,
                        "rationale": f"{a['canonical']} ~ {b['canonical']}",
                    }
                )
    return {"proposals": proposals}


_HANDLERS = {
    "classifier": _classify,
    "entity_extractor": _extract_entities,
    "edge_inferrer": _infer_edges,
    "answerer": _answer,
    "dedup_proposer": _dedup_proposer,
}


class ScriptRunner:
    name = "script"

    def available(self) -> bool:
        return True

    def invoke(self, req: RunnerRequest) -> RunnerResult:
        start = time.perf_counter()
        handler = _HANDLERS.get(req.persona)
        if handler is None:
            return RunnerResult(
                output={},
                runner=self.name,
                duration_ms=int((time.perf_counter() - start) * 1000),
                error=f"unknown persona '{req.persona}'",
            )
        try:
            out = handler(req.input)
            return RunnerResult(
                output=out,
                runner=self.name,
                duration_ms=int((time.perf_counter() - start) * 1000),
            )
        except Exception as e:
            return RunnerResult(
                output={},
                runner=self.name,
                duration_ms=int((time.perf_counter() - start) * 1000),
                error=str(e),
            )
