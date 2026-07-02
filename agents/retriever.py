"""Retriever — hybrid search (BM25 + vector) with metadata pre-filtering and reranking."""

from pathlib import Path

import chromadb
import yaml

from helpers.bm25_index import BM25Index
from helpers.embedder import embed_query
from helpers.reranker import rerank
from helpers.rrf import reciprocal_rank_fusion

_SETTINGS = None
_CHROMA_CLIENT = None
_BM25 = None


def _load_settings():
    global _SETTINGS
    if _SETTINGS is None:
        settings_path = Path(__file__).parent.parent / "config" / "settings.yaml"
        with open(settings_path) as f:
            _SETTINGS = yaml.safe_load(f)
    return _SETTINGS


def _get_chroma():
    global _CHROMA_CLIENT
    if _CHROMA_CLIENT is None:
        settings = _load_settings()
        persist_dir = settings["vector_store"]["persist_directory"]
        _CHROMA_CLIENT = chromadb.PersistentClient(path=persist_dir)
    return _CHROMA_CLIENT


def _get_bm25():
    global _BM25
    if _BM25 is None:
        settings = _load_settings()
        _BM25 = BM25Index(index_dir=settings["bm25"]["index_directory"])
        _BM25.load()
    return _BM25


def apply_metadata_filters(metadata_index: dict, filters: dict) -> list[str]:
    """Narrow candidate pool using metadata filters. Returns eligible chunk IDs."""
    candidates = metadata_index.get("documents", [])

    if filters.get("doc_type"):
        candidates = [d for d in candidates if d.get("doc_type") == filters["doc_type"]]

    if filters.get("domain"):
        candidates = [d for d in candidates if d.get("domain") == filters["domain"]]

    if filters.get("owner"):
        owner_lower = filters["owner"].lower()
        candidates = [d for d in candidates if owner_lower in d.get("owner", "").lower()]

    if filters.get("date_range"):
        start, end = filters["date_range"]
        candidates = [d for d in candidates if start <= d.get("created_at", "") <= end]

    if filters.get("tags"):
        query_tags = set(t.lower() for t in filters["tags"])
        candidates = [
            d for d in candidates
            if query_tags & set(t.lower() for t in d.get("tags", []))
        ]

    candidates = [d for d in candidates if d.get("status") == "approved"]

    eligible_chunk_ids = []
    for doc in candidates:
        eligible_chunk_ids.extend(doc.get("chunk_ids", []))

    return eligible_chunk_ids


def vector_search(query: str, eligible_chunk_ids: list[str], top_k: int = 50) -> list[tuple[str, float]]:
    """Search ChromaDB vector store, filtered to eligible chunks."""
    client = _get_chroma()
    settings = _load_settings()
    collection_name = settings["vector_store"]["collection_name"]

    collection = client.get_collection(collection_name)

    query_embedding = embed_query(query)

    where_filter = None
    if eligible_chunk_ids:
        where_filter = {"chunk_id": {"$in": eligible_chunk_ids}}

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(top_k, len(eligible_chunk_ids)) if eligible_chunk_ids else top_k,
        where=where_filter,
    )

    pairs = []
    if results["ids"] and results["ids"][0]:
        for chunk_id, distance in zip(results["ids"][0], results["distances"][0]):
            score = 1.0 - distance
            pairs.append((chunk_id, score))

    return pairs


def hybrid_search(
    query: str,
    eligible_chunk_ids: list[str],
    top_k: int = 50,
    rrf_k: int = 60,
) -> list[tuple[str, float]]:
    """Run BM25 + vector search and fuse with Reciprocal Rank Fusion."""
    vec_results = vector_search(query, eligible_chunk_ids, top_k=top_k)

    bm25 = _get_bm25()
    bm25_results = bm25.search(query, filter_ids=eligible_chunk_ids, top_k=top_k)

    fused = reciprocal_rank_fusion([vec_results, bm25_results], k=rrf_k)
    return fused[:top_k]


def retrieve(
    query: str,
    search_queries: list[str],
    metadata_filters: dict,
    metadata_index: dict,
) -> list[tuple[dict, float]]:
    """Full retrieval pipeline: filter -> hybrid search -> rerank.

    Returns list of (chunk_dict, score) tuples.
    """
    settings = _load_settings()
    retrieval_cfg = settings["retrieval"]

    eligible_ids = apply_metadata_filters(metadata_index, metadata_filters)

    if not eligible_ids:
        eligible_ids = apply_metadata_filters(metadata_index, {})

    all_search_queries = [query] + (search_queries or [])
    all_results = []
    for q in all_search_queries:
        results = hybrid_search(
            q,
            eligible_ids,
            top_k=retrieval_cfg["bm25_top_k"],
            rrf_k=retrieval_cfg["rrf_k"],
        )
        all_results.append(results)

    combined = reciprocal_rank_fusion(all_results)
    top_chunk_ids = [cid for cid, _ in combined[:retrieval_cfg["bm25_top_k"]]]

    client = _get_chroma()
    collection_name = settings["vector_store"]["collection_name"]
    collection = client.get_collection(collection_name)

    fetched = collection.get(ids=top_chunk_ids, include=["documents", "metadatas"])
    chunk_map = {}
    for i, chunk_id in enumerate(fetched["ids"]):
        chunk_map[chunk_id] = {
            "chunk_id": chunk_id,
            "text": fetched["documents"][i],
            "metadata": fetched["metadatas"][i] if fetched["metadatas"] else {},
        }

    chunks_for_rerank = [chunk_map[cid] for cid in top_chunk_ids if cid in chunk_map]

    reranked = rerank(query, chunks_for_rerank, top_k=retrieval_cfg["reranker_top_k"])
    return reranked
