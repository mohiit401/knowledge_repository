"""Post-retrieval hook — applies confidence thresholding after reranking."""

from pathlib import Path

import yaml

_SETTINGS = None


def _load_settings():
    global _SETTINGS
    if _SETTINGS is None:
        settings_path = Path(__file__).parent.parent / "config" / "settings.yaml"
        with open(settings_path) as f:
            _SETTINGS = yaml.safe_load(f)
    return _SETTINGS


def check_confidence(top_chunks: list[tuple[dict, float]]) -> dict:
    """Check if the top retrieval results meet the confidence threshold.

    Returns:
        dict with: passes_threshold (bool), top_score (float), message (str|None)
    """
    settings = _load_settings()
    threshold = settings["retrieval"]["confidence_threshold"]

    if not top_chunks:
        return {
            "passes_threshold": False,
            "top_score": 0.0,
            "message": "No relevant documents found.",
        }

    top_score = top_chunks[0][1]

    if top_score < threshold:
        chunk = top_chunks[0][0]
        meta = chunk.get("metadata", {})
        return {
            "passes_threshold": False,
            "top_score": top_score,
            "message": (
                "I found some potentially related documents but I'm not confident "
                "they answer your question directly. Here's what's closest:\n"
                f"- {meta.get('doc_title', 'Unknown')} by {meta.get('owner', 'Unknown')}\n"
                "You may want to check with the document owner."
            ),
        }

    return {
        "passes_threshold": True,
        "top_score": top_score,
        "message": None,
    }
