from pathlib import Path

import yaml


_CONFIG = None
_MODEL = None


def _load_config():
    global _CONFIG
    if _CONFIG is None:
        config_path = Path(__file__).parent.parent / "config" / "models.yaml"
        with open(config_path) as f:
            _CONFIG = yaml.safe_load(f)
    return _CONFIG


def _get_model():
    global _MODEL
    if _MODEL is None:
        from FlagEmbedding import FlagReranker

        config = _load_config()
        model_name = config["reranker"]["model"]
        _MODEL = FlagReranker(model_name, use_fp16=True)
    return _MODEL


def rerank(query: str, chunks: list[dict], top_k: int = 5) -> list[tuple[dict, float]]:
    """Rerank chunks using BGE reranker.

    Args:
        query: The user's question.
        chunks: List of chunk dicts, each with at least a 'text' key.
        top_k: Number of top results to return.

    Returns:
        List of (chunk, score) tuples sorted by relevance descending.
    """
    if not chunks:
        return []

    model = _get_model()

    pairs = [[query, chunk["text"]] for chunk in chunks]
    scores = model.compute_score(pairs, normalize=True)

    if isinstance(scores, float):
        scores = [scores]

    scored = list(zip(chunks, scores))
    scored.sort(key=lambda x: x[1], reverse=True)

    return scored[:top_k]
