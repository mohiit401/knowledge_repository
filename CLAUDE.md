# Knowledge Repository

## What This Is
A RAG-based system for answering questions about TextNow analytics:
experiment readouts, analyses, metric definitions, and playbooks.
Sources: Confluence and OneDrive.

## How to Answer a Question
1. Run `python scripts/run_query.py "your question here"`
2. The system will: route → filter → search → rerank → generate → verify

## How to Add a New Document
1. Ensure the document follows naming conventions (see skills/ingest/SKILL.md)
2. Run `python agents/ingestor.py --source confluence --page-id 123456`
   or `python agents/ingestor.py --source onedrive --file-path "path/to/file"`
3. The pre_ingest hook will validate naming and check for duplicates
4. Run `python evals/run_evals.py` to verify nothing broke

## How to Run Evaluations
1. `python evals/run_evals.py` — runs all golden questions
2. `python evals/run_evals.py --verbose` — shows per-question results
3. Results saved to `evals/results/`

## Key Files
- `config/models.yaml` — which model handles which step
- `metadata/metadata_index.yaml` — the document registry
- `evals/golden_questions.yaml` — test cases

## Architecture
The retrieval pipeline has 6 steps:
1. **Query Router** (Haiku) — classifies query type, extracts metadata filters
2. **Metadata Pre-Filter** — narrows candidate pool before vector search
3. **Hybrid Retrieval** — BM25 + vector search fused with Reciprocal Rank Fusion
4. **Reranker** — cross-encoder scores top ~50 candidates
5. **Response Generation** — Haiku for simple lookups, Sonnet for complex queries
6. **Hallucination Guard** — verifies every claim maps to a retrieved chunk

## Setup
```bash
python scripts/setup.py
```

## MCP Servers
- Confluence: configured in Claude Code settings
- OneDrive: configured in Claude Code settings
These are used during ingestion to pull documents.
