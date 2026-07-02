"""Response Generator — produces grounded answers with citations."""

from pathlib import Path

import anthropic
import yaml

from helpers.citations import build_context_block, format_source_footer

_CONFIG = None


def _load_config():
    global _CONFIG
    if _CONFIG is None:
        config_path = Path(__file__).parent.parent / "config" / "models.yaml"
        with open(config_path) as f:
            _CONFIG = yaml.safe_load(f)
    return _CONFIG


GENERATION_PROMPT = """You are an analytics knowledge assistant.
Answer the question using ONLY the sources provided below.

RULES:
1. If the answer is not in the sources, say "I don't have enough information to answer this. The closest documents I found are: [list them]."
2. NEVER infer, guess, or add information not in the sources.
3. For every claim, cite the source: [Source: "Document Title" — Owner Name, Source Type]
4. If sources conflict, state both versions with their sources.
5. Include specific numbers, dates, and metrics exactly as they appear.

SOURCES:
{context}

QUESTION: {query}"""


CONFIDENCE_THRESHOLD = 0.60


def generate_response(
    query: str,
    top_chunks: list[tuple[dict, float]],
    complexity: str = "low",
) -> dict:
    """Generate a grounded response from retrieved chunks.

    Returns dict with: response, model_used, sources, confidence_applied
    """
    if not top_chunks:
        return {
            "response": (
                "I don't have enough information to answer this question. "
                "No relevant documents were found in the knowledge base."
            ),
            "model_used": None,
            "sources": [],
            "confidence_applied": False,
        }

    top_score = top_chunks[0][1] if top_chunks else 0.0

    if top_score < CONFIDENCE_THRESHOLD:
        chunk, score = top_chunks[0]
        meta = chunk.get("metadata", {})
        return {
            "response": (
                "I found some potentially related documents but I'm not confident "
                "they answer your question directly. Here's what's closest:\n"
                f"- {meta.get('doc_title', 'Unknown')} by {meta.get('owner', 'Unknown')}\n"
                "You may want to check with the document owner."
            ),
            "model_used": None,
            "sources": [meta],
            "confidence_applied": True,
        }

    context_block = build_context_block(top_chunks)
    prompt = GENERATION_PROMPT.format(context=context_block, query=query)

    config = _load_config()
    if complexity == "low":
        gen_config = config["response_generation"]["simple"]
    else:
        gen_config = config["response_generation"]["complex"]

    client = anthropic.Anthropic()
    response = client.messages.create(
        model=gen_config["model"],
        max_tokens=gen_config["max_tokens"],
        temperature=gen_config["temperature"],
        messages=[{"role": "user", "content": prompt}],
    )

    response_text = response.content[0].text

    sources = []
    for chunk, _score in top_chunks:
        meta = chunk.get("metadata", {})
        sources.append({
            "doc_title": meta.get("doc_title", "Unknown"),
            "owner": meta.get("owner", "Unknown"),
            "source_url": meta.get("source_url", ""),
            "source_type": meta.get("source_type", ""),
        })

    footer = format_source_footer(sources)
    full_response = response_text + footer

    return {
        "response": full_response,
        "model_used": gen_config["model"],
        "sources": sources,
        "confidence_applied": False,
    }
