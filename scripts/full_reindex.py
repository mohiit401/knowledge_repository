"""Full reindex — rebuild all indexes from scratch."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import chromadb
import yaml

from helpers.bm25_index import BM25Index
from helpers.chunker import chunk_document
from helpers.embedder import embed_texts


def full_reindex():
    """Delete and rebuild both vector and BM25 indexes from metadata."""
    root = Path(__file__).parent.parent

    settings_path = root / "config" / "settings.yaml"
    with open(settings_path) as f:
        settings = yaml.safe_load(f)

    metadata_path = root / "metadata" / "metadata_index.yaml"
    with open(metadata_path) as f:
        metadata_index = yaml.safe_load(f)

    documents = metadata_index.get("documents", [])
    print(f"Reindexing {len(documents)} documents...\n")

    # Reset ChromaDB collection
    chroma = chromadb.PersistentClient(path=settings["vector_store"]["persist_directory"])
    collection_name = settings["vector_store"]["collection_name"]
    try:
        chroma.delete_collection(collection_name)
    except Exception:
        pass
    collection = chroma.create_collection(collection_name)

    # Reset BM25
    bm25 = BM25Index(index_dir=settings["bm25"]["index_directory"])
    all_bm25_chunks = []

    for doc in documents:
        if doc.get("status") != "approved":
            print(f"  SKIP (not approved): {doc.get('title', doc['id'])}")
            continue

        raw_docs_dir = root / "data" / "raw_docs"
        doc_file = None
        for ext in [".txt", ".md", ".docx", ".pdf"]:
            candidate = raw_docs_dir / f"{doc['id']}{ext}"
            if candidate.exists():
                doc_file = candidate
                break

        if doc_file is None:
            print(f"  SKIP (no raw doc): {doc.get('title', doc['id'])}")
            continue

        text = doc_file.read_text(encoding="utf-8") if doc_file.suffix in [".txt", ".md"] else ""
        if not text:
            print(f"  SKIP (empty): {doc.get('title', doc['id'])}")
            continue

        chunks = chunk_document(
            text=text,
            doc_id=doc["id"],
            doc_title=doc.get("title", ""),
            owner=doc.get("owner", "Unknown"),
            source_type=doc.get("source", "unknown"),
        )

        chunk_texts = [c.text for c in chunks]
        embeddings = embed_texts(chunk_texts)

        collection.add(
            ids=[c.chunk_id for c in chunks],
            documents=chunk_texts,
            embeddings=embeddings,
            metadatas=[c.metadata for c in chunks],
        )

        for c in chunks:
            all_bm25_chunks.append({"chunk_id": c.chunk_id, "text": c.text})

        print(f"  Indexed: {doc.get('title', doc['id'])} ({len(chunks)} chunks)")

    bm25.build(all_bm25_chunks)
    print(f"\nReindex complete. {len(all_bm25_chunks)} total chunks indexed.")


if __name__ == "__main__":
    full_reindex()
