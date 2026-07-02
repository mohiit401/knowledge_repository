"""Document Ingestor — pulls, chunks, embeds, and indexes documents."""

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

import chromadb
import yaml

from helpers.chunker import chunk_document
from helpers.confluence_client import ConfluenceClient
from helpers.dedup import check_exact_duplicate, content_hash
from helpers.embedder import embed_texts
from helpers.bm25_index import BM25Index
from helpers.metadata_parser import (
    parse_confluence_title,
    parse_onedrive_filename,
    validate_confluence_title,
    validate_onedrive_filename,
)


def _load_settings():
    settings_path = Path(__file__).parent.parent / "config" / "settings.yaml"
    with open(settings_path) as f:
        return yaml.safe_load(f)


def _load_metadata_index():
    index_path = Path(__file__).parent.parent / "metadata" / "metadata_index.yaml"
    if not index_path.exists():
        return {"documents": [], "index_stats": {}}
    with open(index_path) as f:
        return yaml.safe_load(f) or {"documents": [], "index_stats": {}}


def _save_metadata_index(index: dict):
    index_path = Path(__file__).parent.parent / "metadata" / "metadata_index.yaml"
    with open(index_path, "w") as f:
        yaml.dump(index, f, default_flow_style=False, sort_keys=False)


def _next_doc_id(index: dict) -> str:
    existing_ids = [d.get("id", "") for d in index.get("documents", [])]
    max_num = 0
    for doc_id in existing_ids:
        if doc_id.startswith("doc-"):
            try:
                num = int(doc_id.split("-")[1])
                max_num = max(max_num, num)
            except (IndexError, ValueError):
                pass
    return f"doc-{max_num + 1:03d}"


def ingest_confluence_page(page_id: str) -> dict:
    """Ingest a single Confluence page into the knowledge base."""
    client = ConfluenceClient()
    page_data = client.get_page_content(page_id)

    valid, msg = validate_confluence_title(page_data["title"])
    if not valid:
        print(f"WARNING: Title does not follow naming convention: {msg}")
        print(f"  Title: {page_data['title']}")
        print("  Proceeding with best-effort metadata extraction.")

    dupe_id = check_exact_duplicate(page_data["text"])
    if dupe_id:
        print(f"SKIP: Exact duplicate of {dupe_id}")
        return {"status": "skipped", "reason": "duplicate", "canonical_id": dupe_id}

    parsed = parse_confluence_title(page_data["title"])

    index = _load_metadata_index()
    doc_id = _next_doc_id(index)

    chunks = chunk_document(
        text=page_data["text"],
        doc_id=doc_id,
        doc_title=page_data["title"],
        owner=parsed.owner or page_data.get("created_by", "Unknown"),
        source_type="Confluence",
    )

    chunk_texts = [c.text for c in chunks]
    embeddings = embed_texts(chunk_texts)

    settings = _load_settings()
    chroma = chromadb.PersistentClient(path=settings["vector_store"]["persist_directory"])
    collection = chroma.get_or_create_collection(settings["vector_store"]["collection_name"])

    collection.add(
        ids=[c.chunk_id for c in chunks],
        documents=chunk_texts,
        embeddings=embeddings,
        metadatas=[c.metadata for c in chunks],
    )

    bm25 = BM25Index(index_dir=settings["bm25"]["index_directory"])
    try:
        bm25.load()
    except FileNotFoundError:
        pass
    existing = [{"chunk_id": cid, "text": " ".join(tok)} for cid, tok in zip(bm25.chunk_ids, bm25.corpus)]
    new_chunks = [{"chunk_id": c.chunk_id, "text": c.text} for c in chunks]
    bm25.build(existing + new_chunks)

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    doc_entry = {
        "id": doc_id,
        "title": page_data["title"],
        "source": "confluence",
        "source_url": page_data.get("url", ""),
        "source_id": f"confluence-page-{page_id}",
        "doc_type": parsed.doc_type or "unknown",
        "team": parsed.team or "Unknown",
        "project": parsed.project or "unknown",
        "domain": "unknown",
        "owner": parsed.owner or page_data.get("created_by", "Unknown"),
        "owner_email": "",
        "created_at": page_data.get("created_at", now)[:10],
        "updated_at": page_data.get("updated_at", now)[:10],
        "version": page_data.get("version", 1),
        "status": "draft",
        "tags": [],
        "metrics_referenced": [],
        "chunk_ids": [c.chunk_id for c in chunks],
        "content_hash": content_hash(page_data["text"]),
    }

    index["documents"].append(doc_entry)
    _save_metadata_index(index)

    print(f"Ingested: {page_data['title']} -> {doc_id} ({len(chunks)} chunks)")
    return {"status": "ingested", "doc_id": doc_id, "chunks": len(chunks)}


def ingest_onedrive_file(file_path: str) -> dict:
    """Ingest a local file (downloaded from OneDrive) into the knowledge base."""
    path = Path(file_path)
    if not path.exists():
        print(f"ERROR: File not found: {file_path}")
        return {"status": "error", "reason": "file_not_found"}

    valid, msg = validate_onedrive_filename(path.name)
    if not valid:
        print(f"WARNING: Filename does not follow naming convention: {msg}")
        print(f"  Filename: {path.name}")

    text = _extract_text(path)
    if not text:
        print(f"ERROR: Could not extract text from {file_path}")
        return {"status": "error", "reason": "extraction_failed"}

    dupe_id = check_exact_duplicate(text)
    if dupe_id:
        print(f"SKIP: Exact duplicate of {dupe_id}")
        return {"status": "skipped", "reason": "duplicate", "canonical_id": dupe_id}

    parsed = parse_onedrive_filename(path.name)

    index = _load_metadata_index()
    doc_id = _next_doc_id(index)

    chunks = chunk_document(
        text=text,
        doc_id=doc_id,
        doc_title=path.stem,
        owner=parsed.team or "Unknown",
        source_type="OneDrive",
    )

    chunk_texts = [c.text for c in chunks]
    embeddings = embed_texts(chunk_texts)

    settings = _load_settings()
    chroma = chromadb.PersistentClient(path=settings["vector_store"]["persist_directory"])
    collection = chroma.get_or_create_collection(settings["vector_store"]["collection_name"])

    collection.add(
        ids=[c.chunk_id for c in chunks],
        documents=chunk_texts,
        embeddings=embeddings,
        metadatas=[c.metadata for c in chunks],
    )

    bm25 = BM25Index(index_dir=settings["bm25"]["index_directory"])
    try:
        bm25.load()
    except FileNotFoundError:
        pass
    existing = [{"chunk_id": cid, "text": " ".join(tok)} for cid, tok in zip(bm25.chunk_ids, bm25.corpus)]
    new_chunks_data = [{"chunk_id": c.chunk_id, "text": c.text} for c in chunks]
    bm25.build(existing + new_chunks_data)

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    doc_entry = {
        "id": doc_id,
        "title": path.stem,
        "source": "onedrive",
        "source_url": "",
        "source_id": f"onedrive-{path.name}",
        "doc_type": parsed.doc_type or "unknown",
        "team": parsed.team or "Unknown",
        "project": parsed.project or "unknown",
        "domain": "unknown",
        "owner": "Unknown",
        "owner_email": "",
        "created_at": now[:10],
        "updated_at": now[:10],
        "version": parsed.version or 1,
        "status": "draft",
        "tags": [],
        "metrics_referenced": [],
        "chunk_ids": [c.chunk_id for c in chunks],
        "content_hash": content_hash(text),
    }

    index["documents"].append(doc_entry)
    _save_metadata_index(index)

    print(f"Ingested: {path.name} -> {doc_id} ({len(chunks)} chunks)")
    return {"status": "ingested", "doc_id": doc_id, "chunks": len(chunks)}


def _extract_text(path: Path) -> str:
    """Extract plain text from a document file."""
    suffix = path.suffix.lower()

    if suffix == ".docx":
        from docx import Document
        doc = Document(str(path))
        return "\n".join(para.text for para in doc.paragraphs)

    elif suffix == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)

    elif suffix == ".txt" or suffix == ".md":
        return path.read_text(encoding="utf-8")

    elif suffix == ".pptx":
        from pptx import Presentation
        prs = Presentation(str(path))
        text_parts = []
        for slide in prs.slides:
            for shape in slide.shapes:
                if shape.has_text_frame:
                    text_parts.append(shape.text)
        return "\n".join(text_parts)

    else:
        print(f"WARNING: Unsupported file type {suffix}, attempting plain text read")
        try:
            return path.read_text(encoding="utf-8")
        except Exception:
            return ""


def main():
    parser = argparse.ArgumentParser(description="Ingest documents into the knowledge base")
    parser.add_argument("--source", choices=["confluence", "onedrive"], required=True)
    parser.add_argument("--page-id", help="Confluence page ID")
    parser.add_argument("--file-path", help="Local file path (OneDrive)")
    args = parser.parse_args()

    if args.source == "confluence":
        if not args.page_id:
            print("ERROR: --page-id required for Confluence ingestion")
            sys.exit(1)
        ingest_confluence_page(args.page_id)
    else:
        if not args.file_path:
            print("ERROR: --file-path required for OneDrive ingestion")
            sys.exit(1)
        ingest_onedrive_file(args.file_path)


if __name__ == "__main__":
    main()
