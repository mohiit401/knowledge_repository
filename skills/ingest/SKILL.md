# Skill: Ingest Documents

## When to Use
When adding new documents to the knowledge base from Confluence or OneDrive.

## Naming Conventions (MUST follow)

### OneDrive Files
```
[TEAM]-[DOCTYPE]-[ProjectOrTopic]-[YYYY-MM]-[vN].ext

Examples:
  BA-EXPREADOUT-AdRevenueFrequencyCap-2025-03-v1.docx
  BA-ANALYSIS-ChurnByTenure-2025-01-v2.pptx
  DS-MODELEVAL-PropensityToConvert-2025-04-v1.pdf
```

### Confluence Pages
```
[DOCTYPE] | Project/Topic Name | YYYY-MM | Owner First Last

Examples:
  EXPREADOUT | Ad Revenue Frequency Cap Test | 2025-03 | Jane Smith
  ANALYSIS | Churn Drivers by Tenure Cohort | 2025-01 | Alex Chen
```

### Valid Teams
BA, DS, Product, Eng, Marketing

### Valid Doc Types
EXPREADOUT, ANALYSIS, DEEPDIVE, MODELEVAL, DASHBOARD, METRIC, PLAYBOOK

## Steps

1. **Validate naming** — Check the document follows naming conventions above.

2. **Ingest from Confluence:**
   ```bash
   python agents/ingestor.py --source confluence --page-id <PAGE_ID>
   ```

3. **Ingest from OneDrive:**
   ```bash
   python agents/ingestor.py --source onedrive --file-path "path/to/file.docx"
   ```

4. **Verify** — Run the eval suite to make sure nothing broke:
   ```bash
   python evals/run_evals.py
   ```

5. **Update status** — New documents ingest as `status: "draft"`. To make them searchable, update `metadata/metadata_index.yaml` to set `status: "approved"` after BA review.

## Deduplication
The pipeline automatically checks for exact and near-duplicates. If a duplicate is found, it logs a skip message. Check `metadata/dedup_registry.yaml` for the dedup log.
