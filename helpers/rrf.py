def reciprocal_rank_fusion(
    ranked_lists: list[list[tuple[str, float]]],
    k: int = 60,
) -> list[tuple[str, float]]:
    """Merge multiple ranked lists using Reciprocal Rank Fusion.

    Each ranked_list is a list of (chunk_id, score) tuples, ordered by relevance.
    Returns a fused list of (chunk_id, rrf_score) sorted descending.
    """
    scores: dict[str, float] = {}

    for ranked_list in ranked_lists:
        for rank, (chunk_id, _original_score) in enumerate(ranked_list):
            if chunk_id not in scores:
                scores[chunk_id] = 0.0
            scores[chunk_id] += 1.0 / (rank + k)

    return sorted(scores.items(), key=lambda x: x[1], reverse=True)
