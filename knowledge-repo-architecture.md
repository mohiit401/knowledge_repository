# Knowledge Repository MVP — Architecture Blueprint

## What This System Does

Business analysts and stakeholders ask plain-English questions about past analyses, experiment readouts, and decisions. The system pulls the answer from Confluence pages and OneDrive files, cites the source and the person who created it, and does this fast without making things up.

---

## 1. System Overview

```
┌──────────────────────────────────────────────────────────────┐
│                      USER QUERY                              │
│            "What was the lift on the Q1 ad test?"            │
└──────────────────┬───────────────────────────────────────────┘
                   │
                   ▼
┌──────────────────────────────────────────────────────────────┐
│  STEP 1: QUERY ROUTER  (Haiku — cheap, fast)                │
│  Classifies: simple_lookup | analytical | ambiguous          │
│  Extracts: project, date range, doc type, owner              │
└──────────────────┬───────────────────────────────────────────┘
                   │
                   ▼
┌──────────────────────────────────────────────────────────────┐
│  STEP 2: METADATA PRE-FILTER                                │
│  Narrows 10,000 chunks → ~200 using extracted metadata       │
│  Hard filter BEFORE vector search, not after                 │
└──────────────────┬───────────────────────────────────────────┘
                   │
                   ▼
┌──────────────────────────────────────────────────────────────┐
│  STEP 3: HYBRID RETRIEVAL                                    │
│  BM25 (keyword) + Vector (semantic) → fuse with RRF          │
│  Returns top 50–100 candidates                               │
└──────────────────┬───────────────────────────────────────────┘
                   │
                   ▼
┌──────────────────────────────────────────────────────────────┐
│  STEP 4: RERANKER  (cross-encoder, runs on ~50 chunks)       │
│  Actually reads query vs. each chunk                         │
│  Returns top 5–10 with relevance scores                      │
└──────────────────┬───────────────────────────────────────────┘
                   │
                   ▼
┌──────────────────────────────────────────────────────────────┐
│  STEP 5: RESPONSE GENERATION                                 │
│  Haiku for simple lookups, Sonnet for analytical questions    │
│  Strict grounded-generation prompt: only cite what's found   │
│  Output includes source URL + owner name                     │
└──────────────────┬───────────────────────────────────────────┘
                   │
                   ▼
┌──────────────────────────────────────────────────────────────┐
│  STEP 6: HALLUCINATION GUARD  (Haiku — fast post-check)      │
│  Verifies every claim maps to a retrieved chunk              │
│  Flags unsupported claims, strips or warns                   │
└──────────────────────────────────────────────────────────────┘
```

---

## 2. Nomenclature Rules — How to Store Documents

The system is only as good as the documents it indexes. Garbage naming = garbage retrieval. These rules ensure the ingestion pipeline can extract metadata automatically from filenames and page titles.

### OneDrive File Naming

```
[TEAM]-[DOCTYPE]-[ProjectOrTopic]-[YYYY-MM]-[vN].ext

Examples:
  BA-EXPREADOUT-AdRevenueFrequencyCap-2025-03-v1.docx
  BA-ANALYSIS-ChurnByTenure-2025-01-v2.pptx
  DS-MODELEVAL-PropensityToConvert-2025-04-v1.pdf
  BA-DEEPDIVE-TuneInDropoff-2024-12-v1.xlsx
```

**Rules:**
- TEAM: who owns it (BA, DS, Product, Eng, Marketing)
- DOCTYPE: what kind of document. Pick from a fixed set:
  - EXPREADOUT — experiment / A/B test readout
  - ANALYSIS — ad hoc analysis or deep dive
  - DEEPDIVE — longer investigative analysis
  - MODELEVAL — model performance evaluation
  - DASHBOARD — dashboard documentation
  - METRIC — metric definition or methodology
  - PLAYBOOK — operational playbook
- ProjectOrTopic: PascalCase, no spaces, descriptive
- Date: YYYY-MM of when it was finalized
- Version: v1, v2, etc. — always increment, never overwrite

### Confluence Page Titles

```
[DOCTYPE] | Project/Topic Name | YYYY-MM | Owner First Last

Examples:
  EXPREADOUT | Ad Revenue Frequency Cap Test | 2025-03 | Jane Smith
  ANALYSIS | Churn Drivers by Tenure Cohort | 2025-01 | Alex Chen
  METRIC | WAU Definition and Methodology | 2025-02 | Sam Patel
```

**Confluence Space Structure:**
```
Analytics Knowledge Base (Space)
├── Experiment Readouts/
│   ├── 2025/
│   │   ├── Q1/
│   │   └── Q2/
├── Analyses/
│   ├── Revenue/
│   │   ├── Ad Revenue/
│   │   └── Subscription/
│   ├── Engagement/
│   └── Churn/
├── Metric Definitions/
├── Playbooks/
└── Model Evaluations/
```

**Why This Matters for the RAG System:**
The ingestion pipeline parses the filename/title to auto-extract metadata (doc_type, project, date, owner, version). Without consistent naming, you need manual tagging for every document, which nobody maintains.

---

## 3. Metadata Index — The Registry of Everything

This is the central catalog. The ingestion pipeline writes to it. The query pipeline reads from it to pre-filter. Store it as `metadata_index.yaml` in the repo and sync it to your vector DB's metadata fields.

### Sample metadata_index.yaml

```yaml
# Knowledge Repository Metadata Index
# Auto-generated by ingestion pipeline. Manual edits allowed for corrections.
# Last updated: 2025-07-01T08:00:00Z

documents:

  - id: "doc-001"
    title: "Ad Revenue Frequency Cap A/B Test Readout"
    source: "confluence"
    source_url: "https://textnow.atlassian.net/wiki/spaces/AKB/pages/123456"
    source_id: "confluence-page-123456"  # for dedup tracking
    doc_type: "experiment_readout"
    team: "BA"
    project: "ad_revenue_frequency_cap"
    domain: "revenue"          # revenue | engagement | churn | acquisition | product
    owner: "Jane Smith"
    owner_email: "jane.smith@textnow.com"
    created_at: "2025-03-15"
    updated_at: "2025-03-20"
    version: 1
    status: "approved"         # draft | in_review | approved
    tags:
      - "a/b test"
      - "ad revenue"
      - "frequency cap"
      - "programmatic ads"
    metrics_referenced:
      - "ad_revenue_per_dau"
      - "ad_impressions_per_session"
      - "user_ltv"
    experiment_details:         # only for experiment readouts
      test_name: "freq-cap-q1-2025"
      variant_count: 3
      sample_size: 150000
      duration_days: 21
      outcome: "shipped_variant_b"
      primary_metric: "ad_revenue_per_dau"
      lift: "+4.2%"
      p_value: 0.003
      confidence_level: 0.95
    chunk_ids:                  # links to vector DB chunks
      - "doc-001-chunk-001"
      - "doc-001-chunk-002"
      - "doc-001-chunk-003"
      - "doc-001-chunk-004"
    content_hash: "sha256:a1b2c3d4..."  # for dedup detection

  - id: "doc-002"
    title: "Churn Drivers by Tenure Cohort Deep Dive"
    source: "onedrive"
    source_url: "https://textnow-my.sharepoint.com/:w:/p/achen/doc-xyz"
    source_id: "onedrive-file-xyz-v2"
    doc_type: "analysis"
    team: "BA"
    project: "churn_by_tenure"
    domain: "churn"
    owner: "Alex Chen"
    owner_email: "alex.chen@textnow.com"
    created_at: "2025-01-10"
    updated_at: "2025-02-05"
    version: 2
    status: "approved"
    tags:
      - "churn"
      - "tenure cohorts"
      - "retention"
      - "day-7 retention"
    metrics_referenced:
      - "d7_retention"
      - "d30_retention"
      - "churn_rate_by_cohort"
    chunk_ids:
      - "doc-002-chunk-001"
      - "doc-002-chunk-002"
      - "doc-002-chunk-003"
    content_hash: "sha256:e5f6g7h8..."
    supersedes: null             # if this replaces an older doc, put old doc id here

  - id: "doc-003"
    title: "WAU Definition and Methodology"
    source: "confluence"
    source_url: "https://textnow.atlassian.net/wiki/spaces/AKB/pages/789012"
    source_id: "confluence-page-789012"
    doc_type: "metric_definition"
    team: "BA"
    project: "metric_definitions"
    domain: "engagement"
    owner: "Sam Patel"
    owner_email: "sam.patel@textnow.com"
    created_at: "2025-02-01"
    updated_at: "2025-06-15"
    version: 3
    status: "approved"
    tags:
      - "WAU"
      - "weekly active users"
      - "metric definition"
      - "engagement"
    metrics_referenced:
      - "wau"
      - "dau"
    chunk_ids:
      - "doc-003-chunk-001"
      - "doc-003-chunk-002"
    content_hash: "sha256:i9j0k1l2..."
    supersedes: "doc-003-v2"

# Dedup registry — tracks known duplicates to avoid re-indexing
dedup_registry:
  - canonical_id: "doc-001"
    duplicate_sources:
      - source: "onedrive"
        path: "BA-EXPREADOUT-AdRevenueFrequencyCap-2025-03-v1.docx"
        similarity: 0.97
        action: "skip"   # skip | merge_metadata

# Index stats
index_stats:
  total_documents: 147
  total_chunks: 892
  last_full_reindex: "2025-06-28T02:00:00Z"
  last_incremental_update: "2025-07-01T06:00:00Z"
  sources:
    confluence: 89
    onedrive: 58
  by_doc_type:
    experiment_readout: 42
    analysis: 51
    metric_definition: 23
    playbook: 18
    deep_dive: 13
  by_status:
    approved: 128
    in_review: 12
    draft: 7
```

---

## 4. Ingestion Pipeline — Getting Documents Into the System

### What Happens and In What Order

```
Source (Confluence/OneDrive)
    │
    ▼
STEP A: Pull documents via MCP or API
    │
    ▼
STEP B: Extract text + metadata from filename/title
    │
    ▼
STEP C: Deduplication check (content hash against dedup_registry)
    │  ├─ Duplicate found → skip, log it
    │  └─ New or updated → continue
    │
    ▼
STEP D: Chunk the document
    │  - Target: 300–500 tokens per chunk
    │  - Overlap: 50 tokens between chunks
    │  - Preserve section headers as chunk prefix
    │  - Keep tables/figures as single chunks (don't split mid-table)
    │
    ▼
STEP E: Generate embeddings for each chunk
    │  - Model: text-embedding-3-small (OpenAI) or voyage-3 (Anthropic partner)
    │  - Store: ChromaDB locally or Qdrant for production
    │
    ▼
STEP F: Build/update BM25 index for each chunk
    │  - Library: rank_bm25 (Python) or tantivy (Rust, faster)
    │
    ▼
STEP G: Write metadata to metadata_index.yaml
    │
    ▼
STEP H: Write chunk embeddings + metadata to vector DB
```

### Chunking Strategy (This Matters More Than People Think)

Bad chunking is the #2 cause of hallucination after neighborhood crowding. Here's the approach:

```python
# Conceptual chunking logic
# Each chunk gets a "context header" prepended so it makes sense in isolation

CHUNK_TEMPLATE = """
[Source: {source_type} | Document: {doc_title} | Owner: {owner}]
[Section: {section_header}]

{chunk_text}
"""

# Example: a chunk from an experiment readout
"""
[Source: Confluence | Document: Ad Revenue Frequency Cap Test | Owner: Jane Smith]
[Section: Results — Primary Metric]

Variant B showed a +4.2% lift in ad revenue per DAU (p=0.003, 95% CI).
The control group averaged $0.142/DAU while Variant B averaged $0.148/DAU
over the 21-day test window. Sample size was 75K users per arm.
"""
```

The context header is critical — when the reranker and generator see this chunk, they know *exactly* where it came from without needing to look anything up.

### Deduplication Logic

```python
# Pseudocode for dedup during ingestion

import hashlib

def content_hash(text: str) -> str:
    """Exact duplicate detection."""
    normalized = text.lower().strip()
    return hashlib.sha256(normalized.encode()).hexdigest()

def is_near_duplicate(new_embedding, existing_embeddings, threshold=0.95):
    """Near-duplicate detection via cosine similarity."""
    for existing in existing_embeddings:
        similarity = cosine_sim(new_embedding, existing)
        if similarity > threshold:
            return True, similarity
    return False, 0.0

def handle_duplicate(new_doc, existing_doc):
    """Keep the more authoritative/recent version."""
    # Prefer: Confluence > OneDrive (canonical source)
    # Prefer: more recent updated_at
    # Prefer: higher version number
    if new_doc.updated_at > existing_doc.updated_at:
        return "replace_existing"
    return "skip_new"
```

---

## 5. Retrieval Pipeline — Finding the Right Chunks

### Step-by-Step, With Model Routing

#### Step 1: Query Router (Claude Haiku — ~$0.0001 per query)

This is the cheapest, fastest model. Its only job is to classify the query and extract metadata filters.

```python
ROUTER_PROMPT = """You are a query classifier for an analytics knowledge base.

Given the user's question, return JSON with:
1. query_type: "simple_lookup" | "analytical" | "comparison" | "ambiguous"
2. metadata_filters: extracted filters (any of: doc_type, project, domain,
   owner, date_range, metrics, tags)
3. search_queries: 1-3 reformulated search strings optimized for retrieval
4. complexity: "low" | "medium" | "high"

Rules:
- simple_lookup: "What was the lift on X?" "Who ran the Y test?"
- analytical: "Why did churn increase?" "What drove the Q1 revenue change?"
- comparison: "How did test A compare to test B?"
- ambiguous: query is too vague to answer confidently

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
"""
```

**Why Haiku here:** This step is pure classification and extraction. It doesn't need deep reasoning. Haiku does it in ~200ms for ~$0.0001. Using Sonnet here would cost 10x more and add 500ms for zero quality gain.

#### Step 2: Metadata Pre-Filter

```python
def apply_metadata_filters(metadata_index, filters):
    """
    Narrow the candidate pool BEFORE vector search.
    This is the single biggest latency and accuracy win.
    """
    candidates = metadata_index.documents

    if filters.get("doc_type"):
        candidates = [d for d in candidates if d.doc_type == filters["doc_type"]]

    if filters.get("domain"):
        candidates = [d for d in candidates if d.domain == filters["domain"]]

    if filters.get("date_range"):
        start, end = filters["date_range"]
        candidates = [d for d in candidates
                      if start <= d.created_at <= end]

    if filters.get("tags"):
        query_tags = set(filters["tags"])
        candidates = [d for d in candidates
                      if query_tags & set(d.tags)]  # any overlap

    # Only approved docs by default (drafts excluded)
    candidates = [d for d in candidates if d.status == "approved"]

    # Collect all chunk_ids from matching documents
    eligible_chunk_ids = []
    for doc in candidates:
        eligible_chunk_ids.extend(doc.chunk_ids)

    return eligible_chunk_ids  # pass these to vector DB as ID filter
```

**What this does for crowding:** If the user asks about an experiment readout, you just eliminated every metric definition, playbook, and deep dive from the search space. Instead of competing against 892 chunks, you're searching maybe 150.

#### Step 3: Hybrid Retrieval (BM25 + Vector)

```python
def hybrid_search(query, eligible_chunk_ids, top_k=50):
    """
    Run both retrievers, fuse results with Reciprocal Rank Fusion.
    """
    # Vector search — good at "what is this about?"
    vector_results = vector_db.query(
        query_embedding=embed(query),
        filter={"chunk_id": {"$in": eligible_chunk_ids}},
        top_k=top_k
    )

    # BM25 search — good at exact terms: names, dates, metric names
    bm25_results = bm25_index.search(
        query=query,
        filter_ids=eligible_chunk_ids,
        top_k=top_k
    )

    # Reciprocal Rank Fusion
    # Each result gets a score of 1/(rank + 60)
    # Fusing means the chunk that ranks well in BOTH lists rises to the top
    fused = reciprocal_rank_fusion(
        [vector_results, bm25_results],
        k=60  # standard RRF constant
    )

    return fused[:top_k]

def reciprocal_rank_fusion(ranked_lists, k=60):
    """
    Merge multiple ranked lists. A chunk that appears in multiple lists
    gets boosted. A chunk that ranks #1 in one and #50 in another
    still gets a fair combined score.
    """
    scores = {}
    for ranked_list in ranked_lists:
        for rank, (chunk_id, _) in enumerate(ranked_list):
            if chunk_id not in scores:
                scores[chunk_id] = 0.0
            scores[chunk_id] += 1.0 / (rank + k)

    # Sort by fused score descending
    return sorted(scores.items(), key=lambda x: x[1], reverse=True)
```

**Why hybrid matters:** "What was the p-value on the frequency cap test?" — vector search finds chunks about frequency caps (semantic match), but BM25 finds chunks that literally contain "p-value" and "frequency cap" together. The fusion puts the chunk with the actual number on top.

#### Step 4: Reranker (Cross-Encoder — runs on ~50 chunks)

```python
def rerank(query, candidate_chunks, top_k=5):
    """
    The reranker actually reads each chunk against the query.
    This is the most accurate step but also the slowest per-chunk,
    which is why we only run it on 50 candidates, not 10,000.

    Options:
    - Cohere Rerank API (~$0.001 per 50 chunks, ~300ms)
    - Local cross-encoder: ms-marco-MiniLM-L-12-v2 (free, ~500ms on CPU)
    - Voyage Reranker (if using Voyage embeddings)
    """
    from sentence_transformers import CrossEncoder

    model = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-12-v2")

    pairs = [(query, chunk.text) for chunk in candidate_chunks]
    scores = model.predict(pairs)

    # Pair chunks with scores, sort descending
    scored = list(zip(candidate_chunks, scores))
    scored.sort(key=lambda x: x[1], reverse=True)

    # Return top-k with scores for confidence thresholding
    return scored[:top_k]
```

**Latency note:** The reranker is the slowest step (~300–500ms). But it's the difference between "close enough" and "actually correct." For low-latency, use the Cohere API (batched, fast) or a quantized local model.

#### Step 5: Response Generation (Model-Routed)

```python
def generate_response(query, top_chunks, query_type, complexity):
    """
    Route to the right model based on complexity.
    """
    # Build context with explicit source attribution
    context_block = ""
    for i, (chunk, score) in enumerate(top_chunks):
        context_block += f"""
--- SOURCE {i+1} ---
Document: {chunk.metadata['doc_title']}
Owner: {chunk.metadata['owner']}
Source: {chunk.metadata['source_url']}
Relevance Score: {score:.3f}
Content:
{chunk.text}
"""

    GENERATION_PROMPT = f"""You are an analytics knowledge assistant.
Answer the question using ONLY the sources provided below.

RULES:
1. If the answer is not in the sources, say "I don't have enough information
   to answer this. The closest documents I found are: [list them]."
2. NEVER infer, guess, or add information not in the sources.
3. For every claim, cite the source: [Source: Document Title, Owner Name]
4. If sources conflict, state both versions with their sources.
5. Include specific numbers, dates, and metrics exactly as they appear.

SOURCES:
{context_block}

QUESTION: {query}
"""

    # Route to model based on complexity
    if complexity == "low":
        model = "claude-haiku-4-5-20251001"    # ~$0.001, ~500ms
    elif complexity == "medium":
        model = "claude-sonnet-4-6"             # ~$0.01, ~1.5s
    else:
        model = "claude-sonnet-4-6"             # cap at Sonnet for MVP

    response = anthropic.messages.create(
        model=model,
        max_tokens=1000,
        messages=[{"role": "user", "content": GENERATION_PROMPT}]
    )

    return response, model
```

#### Step 6: Hallucination Guard (Claude Haiku — ~$0.0001)

```python
GUARD_PROMPT = """You are a fact-checker. Given a RESPONSE and the SOURCE
CHUNKS it was generated from, verify every factual claim.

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
  "verdict": "pass" | "fail",
  "claims": [
    {{"claim": "...", "status": "supported", "source_chunk": "..."}},
    ...
  ],
  "unsupported_claims": ["..."],
  "confidence": 0.0 to 1.0
}}
"""
```

**Why a separate guard:** The generator can subtly rephrase a number or interpolate between two sources. The guard catches this because it's a different model call with a different prompt that's specifically looking for mismatches.

---

## 6. Routing Architecture — Cost Table

| Step | Model | Cost per Query | Latency | Why This Model |
|---|---|---|---|---|
| Query Router | Haiku | ~$0.0001 | ~200ms | Classification only, no reasoning needed |
| Metadata Filter | Code (no LLM) | $0 | ~10ms | Pure Python dictionary filtering |
| Hybrid Retrieval | Code (no LLM) | $0 | ~100ms | BM25 + vector math, no LLM |
| Reranker | Cross-encoder or Cohere | ~$0.001 | ~300ms | Specialized model, not general LLM |
| Generation (simple) | Haiku | ~$0.001 | ~500ms | Lookup answer, no synthesis needed |
| Generation (complex) | Sonnet | ~$0.01 | ~1.5s | Needs reasoning across multiple sources |
| Hallucination Guard | Haiku | ~$0.0001 | ~300ms | Binary check, no creativity needed |

**Total cost per query:** ~$0.002–$0.012 depending on complexity

**Total latency:** ~1.0–2.5 seconds end-to-end

**The key insight:** Only 1–2 of the 7 steps use an expensive model. The rest are either cheap models or pure code. This is what "routing" means — matching model capability to task difficulty.

---

## 7. Citation Format in Responses

Every response the system produces should look like this:

```
The Q1 ad frequency cap test (Variant B) showed a +4.2% lift in ad revenue
per DAU (p=0.003), with the control averaging $0.142/DAU vs. $0.148/DAU
for the winning variant. The test ran for 21 days with 75K users per arm.
[Source: "Ad Revenue Frequency Cap Test Readout" — Jane Smith, Confluence]

The team shipped Variant B based on these results and the secondary metric
improvements in impressions per session.
[Source: "Ad Revenue Frequency Cap Test Readout" — Jane Smith, Confluence]

---
📎 Sources:
1. Ad Revenue Frequency Cap Test Readout — Jane Smith
   https://textnow.atlassian.net/wiki/spaces/AKB/pages/123456
2. Q1 Revenue Summary — Alex Chen
   https://textnow-my.sharepoint.com/:w:/p/achen/doc-xyz
```

---

## 8. BA Team Quality Assurance Mechanisms

Before this system is handed to the business, the BA team needs these controls:

### A. Approval Gating

Only documents with `status: "approved"` in the metadata index are searchable. The workflow:

```
Author uploads doc → status: "draft"
                         │
                         ▼
             BA peer reviews → status: "in_review"
                         │
                         ▼
             BA lead approves → status: "approved"  ← NOW searchable
```

Draft and in-review docs are invisible to the system. This prevents half-baked analyses from being cited as fact.

### B. Golden Question Test Suite

Maintain a file of known questions with verified answers. Run this after every re-index.

```yaml
# evals/golden_questions.yaml

test_cases:
  - id: "gq-001"
    question: "What was the lift on the Q1 ad frequency cap test?"
    expected_answer_contains:
      - "+4.2%"
      - "ad revenue per DAU"
      - "p=0.003"
    expected_source: "doc-001"
    expected_owner: "Jane Smith"

  - id: "gq-002"
    question: "How is WAU defined?"
    expected_answer_contains:
      - "7-day"
      - "active"
    expected_source: "doc-003"
    expected_owner: "Sam Patel"

  - id: "gq-003"
    question: "What was the churn rate for 0-30 day tenure users?"
    expected_answer_contains:
      - "churn"
      - "0-30"
    expected_source: "doc-002"
    expected_owner: "Alex Chen"

  - id: "gq-004"
    question: "What is our projected Q3 revenue?"
    expected_behavior: "should_decline"  # no doc covers this
    expected_response_contains:
      - "don't have enough information"
```

### C. Confidence Thresholding

If the reranker's top score is below a threshold, the system doesn't guess — it says what it found and flags uncertainty:

```python
CONFIDENCE_THRESHOLD = 0.60

if top_chunk_score < CONFIDENCE_THRESHOLD:
    response = (
        "I found some potentially related documents but I'm not confident "
        "they answer your question directly. Here's what's closest:\n"
        f"- {top_chunk.metadata['doc_title']} by {top_chunk.metadata['owner']}\n"
        "You may want to check with the document owner."
    )
```

### D. Weekly Accuracy Review

Run the golden question suite weekly. Track:
- Retrieval accuracy: did the right doc land in top-5?
- Answer accuracy: did the response contain the expected facts?
- Hallucination rate: how often did the guard flag unsupported claims?
- Decline accuracy: when the system said "I don't know," was it right to?

---

## 9. GitHub Repo Structure

This is what people clone and run in their Claude Code terminal in VS Code.

```
knowledge-repo/
│
├── CLAUDE.md                      # Project instructions for Claude Code
│
├── config/
│   ├── sources.yaml               # Confluence spaces, OneDrive paths to index
│   ├── models.yaml                # Model routing config (which model for which step)
│   └── settings.yaml              # Chunk size, overlap, thresholds
│
├── metadata/
│   ├── metadata_index.yaml        # The document registry (see Section 3)
│   └── dedup_registry.yaml        # Known duplicates
│
├── skills/                        # Claude Code skills (SKILL.md files)
│   ├── query/
│   │   └── SKILL.md               # How to answer questions from the knowledge base
│   ├── ingest/
│   │   └── SKILL.md               # How to add new documents to the index
│   ├── evaluate/
│   │   └── SKILL.md               # How to run the eval suite
│   └── admin/
│       └── SKILL.md               # How to manage the index, dedup, reindex
│
├── agents/
│   ├── router.py                  # Query classification + metadata extraction
│   ├── retriever.py               # Hybrid search + reranking pipeline
│   ├── generator.py               # Response generation with citations
│   ├── guard.py                   # Hallucination verification
│   └── ingestor.py                # Document ingestion pipeline
│
├── hooks/
│   ├── pre_ingest.py              # Validates naming convention, checks for dupes
│   ├── post_retrieve.py           # Applies reranking, confidence thresholding
│   ├── post_generate.py           # Runs hallucination guard
│   └── on_index_update.py         # Triggers eval suite after reindex
│
├── helpers/
│   ├── chunker.py                 # Document chunking with context headers
│   ├── embedder.py                # Embedding generation (wraps OpenAI/Voyage API)
│   ├── bm25_index.py              # BM25 index build and search
│   ├── rrf.py                     # Reciprocal Rank Fusion implementation
│   ├── reranker.py                # Cross-encoder reranking wrapper
│   ├── metadata_parser.py         # Extracts metadata from filenames/titles
│   ├── dedup.py                   # Content hashing + near-duplicate detection
│   ├── citations.py               # Formats source citations in responses
│   └── confluence_client.py       # Confluence API / MCP wrapper
│
├── evals/
│   ├── golden_questions.yaml      # Known Q&A pairs for accuracy testing
│   ├── run_evals.py               # Evaluation runner
│   ├── score_response.py          # Scoring logic (retrieval accuracy, answer quality)
│   └── results/                   # Historical eval results
│       └── eval_2025-07-01.json
│
├── data/
│   ├── vector_store/              # ChromaDB persistent storage (gitignored)
│   ├── bm25_index/                # Serialized BM25 index (gitignored)
│   └── raw_docs/                  # Cached raw documents (gitignored)
│
├── scripts/
│   ├── full_reindex.py            # Rebuild everything from scratch
│   ├── incremental_update.py      # Add/update changed docs only
│   ├── run_query.py               # CLI for testing individual queries
│   └── setup.py                   # First-time setup (install deps, init DBs)
│
├── .gitignore
├── requirements.txt
├── pyproject.toml
└── README.md
```

### CLAUDE.md — The Project Brain

This is what Claude Code reads when someone opens the repo. It tells Claude how to use the system:

```markdown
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

## MCP Servers
- Confluence: configured in Claude Code settings
- OneDrive: configured in Claude Code settings
These are used during ingestion to pull documents.
```

---

## 10. Build Sequence — What to Build First

### Phase 1: Walking Skeleton (Week 1–2)

Build the minimum loop that actually works end-to-end:

1. **Manually ingest 10 documents** — 5 from Confluence, 5 from OneDrive
2. **Chunk them** with the context-header approach
3. **Embed and store** in ChromaDB (local, zero infrastructure)
4. **Build a basic BM25 index** alongside
5. **Wire up a single `run_query.py`** that does vector search → Sonnet generation
6. **Test with 5 golden questions**

No routing, no reranker, no guard yet. Just prove the loop works.

### Phase 2: Add Quality Layers (Week 3–4)

7. **Add the query router** (Haiku classification)
8. **Add metadata pre-filtering** (parse the metadata index)
9. **Add hybrid retrieval** (BM25 + vector with RRF)
10. **Add the reranker** (cross-encoder on top-50)
11. **Add the hallucination guard** (Haiku post-check)
12. **Expand golden questions to 20+**

### Phase 3: Scale and Operationalize (Week 5–6)

13. **Build the full ingestion pipeline** with MCP connectors
14. **Add deduplication** (content hash + cosine similarity)
15. **Add incremental update** (only re-ingest changed docs)
16. **Add the approval workflow** (status field gating)
17. **Package as Claude Code project** with skills and CLAUDE.md
18. **Run at realistic scale** (all your actual documents)

### Phase 4: Hand to Business (Week 7+)

19. **BA team runs 1 week of parallel testing** — answer questions both
    manually and via the system, compare accuracy
20. **Build a feedback mechanism** — users can flag wrong answers
21. **Set up weekly eval runs** with accuracy tracking
22. **Write the internal user guide**

---

## 11. Latency Budget Breakdown

Target: < 2.5 seconds for simple queries, < 4 seconds for complex.

| Step | Target | How to Stay Under |
|---|---|---|
| Router (Haiku) | 200ms | Use streaming=false, short prompt |
| Metadata filter | 10ms | In-memory YAML lookup, no DB call |
| BM25 search | 50ms | Pre-built index in memory |
| Vector search | 100ms | ChromaDB local, or Qdrant with HNSW |
| RRF fusion | 5ms | Pure Python dict merge |
| Reranker | 300ms | Cohere API batch, or quantized local model |
| Generation (Haiku) | 500ms | Short context, streaming to user |
| Generation (Sonnet) | 1500ms | Only for complex queries |
| Hallucination guard | 300ms | Haiku, short structured prompt |

**Optimization levers if too slow:**
- Cache frequent queries (same question in 24hrs → serve cached answer)
- Pre-compute embeddings for common query patterns
- Run reranker and guard in parallel (guard checks chunks while generation runs)
- Skip guard for high-confidence responses (reranker score > 0.9)
