# Skill: Query the Knowledge Base

## When to Use
When a user asks a question about past analyses, experiments, metrics, or decisions.

## Steps

1. **Route the query** — Run `python -m agents.router "<question>"` to classify the query type and extract metadata filters.

2. **Run the full pipeline** — Run `python scripts/run_query.py "<question>" --verbose` to execute the complete retrieval-augmented generation pipeline:
   - Metadata pre-filtering
   - Hybrid search (BM25 + vector)
   - Reranking
   - Response generation
   - Hallucination guard

3. **Review the output** — Check that:
   - Sources are cited with document title and owner
   - Numbers and metrics match the source documents
   - The hallucination guard passed

4. **If the system declines** — If the response says "I don't have enough information":
   - This is correct behavior when no relevant document exists
   - Suggest the user check with the document owner or rephrase the question
   - Do NOT make up an answer

## Example
```bash
python scripts/run_query.py "What was the lift on the Q1 ad frequency cap test?" --verbose
```

## Response Format
Every response must include:
- Inline citations: [Source: "Document Title" — Owner Name, Source Type]
- Source footer with URLs at the end
