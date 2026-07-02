def format_inline_citation(doc_title: str, owner: str, source_type: str) -> str:
    """Format an inline citation for use within response text."""
    return f'[Source: "{doc_title}" — {owner}, {source_type.title()}]'


def format_source_footer(sources: list[dict]) -> str:
    """Format the source footer that appears at the end of a response.

    Each source dict should have: doc_title, owner, source_url
    """
    if not sources:
        return ""

    lines = ["\n---", "\U0001f4ce Sources:"]
    seen = set()

    for i, src in enumerate(sources, 1):
        key = src.get("source_url", src.get("doc_title"))
        if key in seen:
            continue
        seen.add(key)

        title = src.get("doc_title", "Unknown")
        owner = src.get("owner", "Unknown")
        url = src.get("source_url", "")
        lines.append(f"{i}. {title} — {owner}")
        if url:
            lines.append(f"   {url}")

    return "\n".join(lines)


def build_context_block(chunks: list[tuple[dict, float]]) -> str:
    """Build the context block for the generation prompt from reranked chunks."""
    blocks = []
    for i, (chunk, score) in enumerate(chunks, 1):
        meta = chunk.get("metadata", {})
        block = (
            f"\n--- SOURCE {i} ---\n"
            f"Document: {meta.get('doc_title', 'Unknown')}\n"
            f"Owner: {meta.get('owner', 'Unknown')}\n"
            f"Source: {meta.get('source_url', 'N/A')}\n"
            f"Relevance Score: {score:.3f}\n"
            f"Content:\n{chunk.get('text', '')}\n"
        )
        blocks.append(block)
    return "".join(blocks)
