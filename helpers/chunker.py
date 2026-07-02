import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    text: str
    metadata: dict = field(default_factory=dict)


CHUNK_TEMPLATE = (
    "[Source: {source_type} | Document: {doc_title} | Owner: {owner}]\n"
    "[Section: {section_header}]\n\n"
    "{chunk_text}"
)

_SETTINGS = None


def _load_settings():
    global _SETTINGS
    if _SETTINGS is None:
        settings_path = Path(__file__).parent.parent / "config" / "settings.yaml"
        with open(settings_path) as f:
            _SETTINGS = yaml.safe_load(f)
    return _SETTINGS


def estimate_tokens(text: str) -> int:
    return len(text.split())


def split_into_sections(text: str) -> list[tuple[str, str]]:
    """Split document text into (header, body) pairs by markdown-style headers."""
    sections = []
    current_header = "Introduction"
    current_body = []

    for line in text.split("\n"):
        if re.match(r"^#{1,4}\s+", line):
            if current_body:
                sections.append((current_header, "\n".join(current_body).strip()))
            current_header = re.sub(r"^#{1,4}\s+", "", line).strip()
            current_body = []
        else:
            current_body.append(line)

    if current_body:
        sections.append((current_header, "\n".join(current_body).strip()))

    return sections


def _is_table_block(text: str) -> bool:
    lines = text.strip().split("\n")
    pipe_lines = sum(1 for line in lines if "|" in line)
    return pipe_lines > len(lines) * 0.5


def chunk_section(section_text: str, target_tokens: int, overlap_tokens: int) -> list[str]:
    """Split a section into overlapping chunks, preserving tables."""
    if _is_table_block(section_text) and estimate_tokens(section_text) <= target_tokens * 1.5:
        return [section_text]

    words = section_text.split()
    chunks = []
    start = 0

    while start < len(words):
        end = min(start + target_tokens, len(words))
        chunk_text = " ".join(words[start:end])
        chunks.append(chunk_text)
        start = end - overlap_tokens if end < len(words) else end

    return chunks


def chunk_document(
    text: str,
    doc_id: str,
    doc_title: str,
    owner: str,
    source_type: str,
) -> list[Chunk]:
    """Chunk a document with context headers prepended to each chunk."""
    settings = _load_settings()
    chunking_cfg = settings.get("chunking", {})
    target_tokens = chunking_cfg.get("target_tokens", 400)
    overlap_tokens = chunking_cfg.get("overlap_tokens", 50)

    sections = split_into_sections(text)
    chunks = []
    chunk_counter = 0

    for section_header, section_body in sections:
        if not section_body.strip():
            continue

        raw_chunks = chunk_section(section_body, target_tokens, overlap_tokens)

        for raw_text in raw_chunks:
            chunk_counter += 1
            chunk_id = f"{doc_id}-chunk-{chunk_counter:03d}"

            full_text = CHUNK_TEMPLATE.format(
                source_type=source_type,
                doc_title=doc_title,
                owner=owner,
                section_header=section_header,
                chunk_text=raw_text,
            )

            chunks.append(Chunk(
                chunk_id=chunk_id,
                doc_id=doc_id,
                text=full_text,
                metadata={
                    "doc_id": doc_id,
                    "doc_title": doc_title,
                    "owner": owner,
                    "source_type": source_type,
                    "section_header": section_header,
                },
            ))

    return chunks
