import hashlib
from pathlib import Path

import numpy as np
import yaml


def content_hash(text: str) -> str:
    """Generate SHA-256 hash of normalized text for exact duplicate detection."""
    normalized = text.lower().strip()
    return f"sha256:{hashlib.sha256(normalized.encode()).hexdigest()}"


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Compute cosine similarity between two vectors."""
    a = np.array(vec_a)
    b = np.array(vec_b)
    dot = np.dot(a, b)
    norm = np.linalg.norm(a) * np.linalg.norm(b)
    if norm == 0:
        return 0.0
    return float(dot / norm)


def is_near_duplicate(
    new_embedding: list[float],
    existing_embeddings: list[list[float]],
    threshold: float = 0.95,
) -> tuple[bool, float]:
    """Check if a new embedding is a near-duplicate of any existing one."""
    for existing in existing_embeddings:
        sim = cosine_similarity(new_embedding, existing)
        if sim > threshold:
            return True, sim
    return False, 0.0


def check_exact_duplicate(text: str, dedup_registry_path: str = "metadata/dedup_registry.yaml") -> str | None:
    """Check if content hash exists in the dedup registry. Returns canonical doc ID if found."""
    hash_val = content_hash(text)
    registry_path = Path(dedup_registry_path)

    if not registry_path.exists():
        return None

    with open(registry_path) as f:
        registry = yaml.safe_load(f) or {}

    hashes = registry.get("content_hashes", {})
    return hashes.get(hash_val)


def handle_duplicate(new_doc: dict, existing_doc: dict) -> str:
    """Decide how to handle a duplicate. Returns 'replace_existing' or 'skip_new'."""
    source_priority = {"confluence": 2, "onedrive": 1}
    new_priority = source_priority.get(new_doc.get("source", ""), 0)
    existing_priority = source_priority.get(existing_doc.get("source", ""), 0)

    if new_priority > existing_priority:
        return "replace_existing"

    if new_doc.get("updated_at", "") > existing_doc.get("updated_at", ""):
        return "replace_existing"

    if new_doc.get("version", 0) > existing_doc.get("version", 0):
        return "replace_existing"

    return "skip_new"
