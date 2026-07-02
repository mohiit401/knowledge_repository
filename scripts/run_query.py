"""CLI for testing individual queries against the knowledge base."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.router import route_query
from agents.retriever import retrieve
from agents.generator import generate_response
from agents.guard import apply_guard, verify_response
from hooks.post_retrieve import check_confidence

import yaml


def run_query(question: str, skip_guard: bool = False, verbose: bool = False) -> str:
    """Run a question through the full RAG pipeline."""
    if verbose:
        print(f"Query: {question}\n")

    # Step 1: Route
    if verbose:
        print("Step 1: Routing query...")
    routed = route_query(question)
    if verbose:
        print(f"  Type: {routed.get('query_type')}")
        print(f"  Complexity: {routed.get('complexity')}")
        print(f"  Filters: {json.dumps(routed.get('metadata_filters', {}))}")
        print(f"  Search queries: {routed.get('search_queries')}\n")

    # Step 2-4: Retrieve (includes metadata filter, hybrid search, rerank)
    if verbose:
        print("Steps 2-4: Retrieving and reranking...")
    metadata_index_path = Path(__file__).parent.parent / "metadata" / "metadata_index.yaml"
    with open(metadata_index_path) as f:
        metadata_index = yaml.safe_load(f)

    chunks = retrieve(
        query=question,
        search_queries=routed.get("search_queries", []),
        metadata_filters=routed.get("metadata_filters", {}),
        metadata_index=metadata_index,
    )

    if verbose:
        print(f"  Retrieved {len(chunks)} chunks")
        for i, (chunk, score) in enumerate(chunks):
            meta = chunk.get("metadata", {})
            print(f"  [{i+1}] {meta.get('doc_title', '?')} (score: {score:.3f})")
        print()

    # Confidence check
    confidence = check_confidence(chunks)
    if not confidence["passes_threshold"]:
        if verbose:
            print(f"  Low confidence ({confidence['top_score']:.3f}), returning uncertainty message\n")
        return confidence["message"]

    # Step 5: Generate
    if verbose:
        print("Step 5: Generating response...")
    gen_result = generate_response(
        query=question,
        top_chunks=chunks,
        complexity=routed.get("complexity", "low"),
    )
    if verbose:
        print(f"  Model: {gen_result['model_used']}\n")

    response_text = gen_result["response"]

    # Step 6: Hallucination guard
    if not skip_guard:
        if verbose:
            print("Step 6: Running hallucination guard...")
        guard_result = verify_response(response_text, chunks)
        response_text = apply_guard(response_text, guard_result)
        if verbose:
            print(f"  Verdict: {guard_result.get('verdict')}")
            print(f"  Confidence: {guard_result.get('confidence')}\n")

    return response_text


def main():
    parser = argparse.ArgumentParser(description="Query the knowledge base")
    parser.add_argument("question", help="The question to ask")
    parser.add_argument("--skip-guard", action="store_true", help="Skip hallucination guard")
    parser.add_argument("--verbose", "-v", action="store_true", help="Show pipeline details")
    args = parser.parse_args()

    result = run_query(args.question, skip_guard=args.skip_guard, verbose=args.verbose)
    print("\n" + "=" * 60)
    print(result)


if __name__ == "__main__":
    main()
