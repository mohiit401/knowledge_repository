"""Query Router — classifies queries and extracts metadata filters using Haiku."""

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


ROUTER_PROMPT = """You are a query classifier for an analytics knowledge base.

Given the user's question, return JSON with:
1. query_type: "simple_lookup" | "analytical" | "comparison" | "ambiguous"
2. metadata_filters: extracted filters (any of: doc_type, project, domain, owner, date_range, metrics, tags)
3. search_queries: 1-3 reformulated search strings optimized for retrieval
4. complexity: "low" | "medium" | "high"

Rules:
- simple_lookup: "What was the lift on X?" "Who ran the Y test?"
- analytical: "Why did churn increase?" "What drove the Q1 revenue change?"
- comparison: "How did test A compare to test B?"
- ambiguous: query is too vague to answer confidently

Valid doc_type values: experiment_readout, analysis, deep_dive, model_evaluation, dashboard, metric_definition, playbook
Valid domain values: revenue, engagement, churn, acquisition, product

Example:
User: "What was the lift on the ad frequency cap test?"
Output:
{
  "query_type": "simple_lookup",
  "metadata_filters": {
    "doc_type": "experiment_readout",
    "tags": ["frequency cap", "ad revenue"]
  },
  "search_queries": [
    "ad frequency cap test results lift",
    "frequency cap experiment readout primary metric"
  ],
  "complexity": "low"
}

Return ONLY valid JSON, no other text."""


def route_query(query: str) -> dict:
    """Classify a user query and extract metadata filters.

    Returns dict with: query_type, metadata_filters, search_queries, complexity
    """
    config = _load_config()
    router_config = config["query_router"]

    client = anthropic.Anthropic()
    response = client.messages.create(
        model=router_config["model"],
        max_tokens=router_config["max_tokens"],
        temperature=router_config["temperature"],
        messages=[
            {"role": "user", "content": f"{ROUTER_PROMPT}\n\nUser question: {query}"}
        ],
    )

    raw = response.content[0].text.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1].rsplit("```", 1)[0]

    return json.loads(raw)


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python -m agents.router 'your question here'")
        sys.exit(1)

    result = route_query(sys.argv[1])
    print(json.dumps(result, indent=2))
