# Skill: Admin — Manage the Knowledge Base

## When to Use
For index management, deduplication, reindexing, and metadata corrections.

## Common Operations

### Full Reindex
Rebuild all indexes from scratch. Use when chunks are corrupted or settings have changed.
```bash
python scripts/full_reindex.py
```

### Incremental Update
Check for new or changed documents without rebuilding everything.
```bash
python scripts/incremental_update.py
```

### Check for Duplicates
Review the dedup registry at `metadata/dedup_registry.yaml`. Known duplicates are logged with similarity scores and the action taken (skip or merge).

### Update Document Status
Edit `metadata/metadata_index.yaml` to change a document's status through the approval workflow:
- `draft` — just ingested, not searchable
- `in_review` — under BA peer review
- `approved` — searchable by the system

### Correct Metadata
If auto-extracted metadata is wrong, edit `metadata/metadata_index.yaml` directly. Fields you might correct:
- `domain`: revenue | engagement | churn | acquisition | product
- `tags`: add relevant search terms
- `owner` / `owner_email`: fix attribution
- `metrics_referenced`: list of metric names referenced in the doc

### View Index Stats
Check the `index_stats` section at the bottom of `metadata/metadata_index.yaml` for:
- Total documents and chunks
- Breakdown by source, doc type, and status
- Last reindex timestamps

### Model Configuration
Edit `config/models.yaml` to change which model handles which pipeline step. All model routing decisions are centralized there.

### Retrieval Tuning
Edit `config/settings.yaml` to adjust:
- `chunking.target_tokens` — chunk size (default: 400)
- `retrieval.confidence_threshold` — when to decline (default: 0.60)
- `retrieval.reranker_top_k` — how many chunks to return (default: 5)
- `retrieval.rrf_k` — RRF fusion constant (default: 60)
