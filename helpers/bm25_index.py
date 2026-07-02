import pickle
import re
from pathlib import Path

from rank_bm25 import BM25Okapi


class BM25Index:
    def __init__(self, index_dir: str = "data/bm25_index"):
        self.index_dir = Path(index_dir)
        self.index_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.index_dir / "bm25_index.pkl"
        self.corpus: list[str] = []
        self.chunk_ids: list[str] = []
        self.bm25: BM25Okapi | None = None

    def _tokenize(self, text: str) -> list[str]:
        text = text.lower()
        text = re.sub(r"[^a-z0-9\s]", " ", text)
        return text.split()

    def build(self, chunks: list[dict]):
        """Build BM25 index from a list of chunks with 'chunk_id' and 'text' keys."""
        self.corpus = []
        self.chunk_ids = []

        for chunk in chunks:
            self.chunk_ids.append(chunk["chunk_id"])
            self.corpus.append(self._tokenize(chunk["text"]))

        self.bm25 = BM25Okapi(self.corpus)
        self.save()

    def search(self, query: str, filter_ids: list[str] | None = None, top_k: int = 50) -> list[tuple[str, float]]:
        """Search the index, returning (chunk_id, score) tuples."""
        if self.bm25 is None:
            self.load()

        tokenized_query = self._tokenize(query)
        scores = self.bm25.get_scores(tokenized_query)

        scored = list(zip(self.chunk_ids, scores))

        if filter_ids is not None:
            filter_set = set(filter_ids)
            scored = [(cid, s) for cid, s in scored if cid in filter_set]

        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]

    def save(self):
        data = {
            "corpus": self.corpus,
            "chunk_ids": self.chunk_ids,
            "bm25": self.bm25,
        }
        with open(self.index_path, "wb") as f:
            pickle.dump(data, f)

    def load(self):
        if not self.index_path.exists():
            raise FileNotFoundError(f"BM25 index not found at {self.index_path}. Run ingestion first.")
        with open(self.index_path, "rb") as f:
            data = pickle.load(f)
        self.corpus = data["corpus"]
        self.chunk_ids = data["chunk_ids"]
        self.bm25 = data["bm25"]
