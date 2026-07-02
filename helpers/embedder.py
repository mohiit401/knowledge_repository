from pathlib import Path

import yaml
from openai import OpenAI

_CONFIG = None
_CLIENT = None


def _load_config():
    global _CONFIG
    if _CONFIG is None:
        config_path = Path(__file__).parent.parent / "config" / "models.yaml"
        with open(config_path) as f:
            _CONFIG = yaml.safe_load(f)
    return _CONFIG


def _get_client():
    global _CLIENT
    if _CLIENT is None:
        _CLIENT = OpenAI()
    return _CLIENT


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Generate embeddings for a list of texts using the configured model."""
    config = _load_config()
    emb_config = config["embeddings"]
    model = emb_config["model"]

    client = _get_client()
    response = client.embeddings.create(model=model, input=texts)
    return [item.embedding for item in response.data]


def embed_query(query: str) -> list[float]:
    """Generate embedding for a single query string."""
    return embed_texts([query])[0]
