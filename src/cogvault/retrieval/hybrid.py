def fuse(rankings: dict[str, list[dict]], weights: dict[str, float], k: int = 12) -> list[dict]:
    scores: dict[int, float] = {}
    for source, ranking in rankings.items():
        w = weights.get(source, 0.0)
        for rank, item in enumerate(ranking):
            cid = item["chunk_id"]
            scores[cid] = scores.get(cid, 0.0) + w / (60 + rank)
    sorted_ids = sorted(scores, key=scores.get, reverse=True)[:k]
    by_id = {item["chunk_id"]: item for ranking in rankings.values() for item in ranking}
    return [{**by_id[cid], "fused_score": scores[cid]} for cid in sorted_ids]
