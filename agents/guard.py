"""Hallucination Guard — verifies every claim in a response maps to a source chunk."""

import json
from pathlib import Path

import anthropic
import yaml

_CONFIG = None


def _load_config():
    global _CONFIG
    if _CONFIG is None:
        config_path = Path(__file__).parent.parent / "config" / "models.yaml"
        with open(config_path) as f:
            _CONFIG = yaml.safe_load(f)
    return _CONFIG


GUARD_PROMPT = """You are a fact-checker. Given a RESPONSE and the SOURCE CHUNKS it was generated from, verify every factual claim.

For each claim in the response, output:
- SUPPORTED: the claim directly appears in a source chunk
- UNSUPPORTED: the claim does NOT appear in any source chunk
- MODIFIED: the claim is close to a source but altered (wrong number, etc.)

If any claim is UNSUPPORTED or MODIFIED, flag it.

RESPONSE:
{response}

SOURCE CHUNKS:
{chunks}

Output JSON:
{{
  "verdict": "pass" or "fail",
  "claims": [
    {{"claim": "...", "status": "supported", "source_chunk": "..."}},
    ...
  ],
  "unsupported_claims": ["..."],
  "confidence": 0.0 to 1.0
}}

Return ONLY valid JSON, no other text."""


def verify_response(response_text: str, chunks: list[tuple[dict, float]]) -> dict:
    """Check a generated response against its source chunks.

    Returns dict with: verdict, claims, unsupported_claims, confidence
    """
    chunks_text = ""
    for i, (chunk, score) in enumerate(chunks, 1):
        chunks_text += f"\n--- CHUNK {i} (score: {score:.3f}) ---\n{chunk.get('text', '')}\n"

    prompt = GUARD_PROMPT.format(response=response_text, chunks=chunks_text)

    config = _load_config()
    guard_config = config["hallucination_guard"]

    client = anthropic.Anthropic()
    result = client.messages.create(
        model=guard_config["model"],
        max_tokens=guard_config["max_tokens"],
        temperature=guard_config["temperature"],
        messages=[{"role": "user", "content": prompt}],
    )

    raw = result.content[0].text.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1].rsplit("```", 1)[0]

    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {
            "verdict": "error",
            "claims": [],
            "unsupported_claims": [],
            "confidence": 0.0,
            "raw_response": raw,
        }


def apply_guard(response_text: str, guard_result: dict) -> str:
    """Modify response based on guard results — add warnings for unsupported claims."""
    if guard_result.get("verdict") == "pass":
        return response_text

    unsupported = guard_result.get("unsupported_claims", [])
    if not unsupported:
        return response_text

    warning = (
        "\n\n---\n"
        "**Note:** The following claims could not be fully verified against the source documents:\n"
    )
    for claim in unsupported:
        warning += f"- {claim}\n"
    warning += "Please verify these details with the original document owners."

    return response_text + warning
