from dataclasses import dataclass


@dataclass
class QueryPlan:
    mode: str  # "fts" | "vector" | "graph" | "hybrid"
    k: int = 12
    use_cache: bool = True


_COUNT_PATTERNS = ("how many", "count of", "number of")
_RELATIONSHIP_PATTERNS = (
    "tell me about",
    "what do we know about",
    "relationship between",
    "who is",
    "who worked",
    "connected to",
)


def plan_query(
    question: str,
    default_mode: str = "hybrid",
    default_k: int = 12,
    available_entity_names: list[str] | None = None,
) -> QueryPlan:
    q = question.strip().lower()
    if any(p in q for p in _COUNT_PATTERNS):
        return QueryPlan(mode="fts", k=default_k)
    if any(p in q for p in _RELATIONSHIP_PATTERNS):
        # only use graph if at least one entity is mentioned
        if available_entity_names:
            mentioned = [n for n in available_entity_names if n.lower() in q]
            if mentioned:
                return QueryPlan(mode="graph", k=default_k)
    if q.endswith("?") and len(q.split()) <= 8:
        return QueryPlan(mode="vector", k=default_k)
    return QueryPlan(mode=default_mode, k=default_k)
