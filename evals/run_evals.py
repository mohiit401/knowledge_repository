"""Evaluation runner — executes the golden question test suite."""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent.parent))

from evals.score_response import score_response


def load_golden_questions() -> list[dict]:
    gq_path = Path(__file__).parent / "golden_questions.yaml"
    with open(gq_path) as f:
        data = yaml.safe_load(f)
    return data.get("test_cases", [])


def run_single_eval(test_case: dict, verbose: bool = False) -> dict:
    """Run a single golden question through the full pipeline."""
    from agents.router import route_query
    from agents.retriever import retrieve
    from agents.generator import generate_response
    from agents.guard import verify_response

    question = test_case["question"]
    result = {"id": test_case["id"], "question": question}

    try:
        routed = route_query(question)
        result["routed"] = routed

        metadata_index_path = Path(__file__).parent.parent / "metadata" / "metadata_index.yaml"
        with open(metadata_index_path) as f:
            metadata_index = yaml.safe_load(f)

        chunks = retrieve(
            query=question,
            search_queries=routed.get("search_queries", []),
            metadata_filters=routed.get("metadata_filters", {}),
            metadata_index=metadata_index,
        )

        gen_result = generate_response(
            query=question,
            top_chunks=chunks,
            complexity=routed.get("complexity", "low"),
        )

        guard_result = verify_response(gen_result["response"], chunks)

        result["response"] = gen_result["response"]
        result["model_used"] = gen_result["model_used"]
        result["guard_verdict"] = guard_result.get("verdict", "unknown")
        result["guard_confidence"] = guard_result.get("confidence", 0.0)

        score = score_response(test_case, gen_result["response"], chunks)
        result["score"] = score
        result["status"] = "completed"

    except Exception as e:
        result["status"] = "error"
        result["error"] = str(e)
        result["score"] = {"retrieval_hit": False, "answer_accuracy": 0.0, "overall": 0.0}

    if verbose:
        print(f"\n{'='*60}")
        print(f"Test: {test_case['id']} - {question}")
        print(f"Status: {result['status']}")
        if result.get("score"):
            s = result["score"]
            print(f"Retrieval hit: {s.get('retrieval_hit', 'N/A')}")
            print(f"Answer accuracy: {s.get('answer_accuracy', 'N/A')}")
            print(f"Overall: {s.get('overall', 'N/A')}")

    return result


def run_all_evals(verbose: bool = False) -> dict:
    """Run all golden questions and produce a summary report."""
    test_cases = load_golden_questions()
    results = []

    print(f"Running {len(test_cases)} golden questions...")
    for tc in test_cases:
        result = run_single_eval(tc, verbose=verbose)
        results.append(result)
        status_char = "." if result["status"] == "completed" else "X"
        if not verbose:
            print(status_char, end="", flush=True)

    if not verbose:
        print()

    completed = [r for r in results if r["status"] == "completed"]
    errors = [r for r in results if r["status"] == "error"]

    summary = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "total_tests": len(test_cases),
        "completed": len(completed),
        "errors": len(errors),
        "results": results,
    }

    if completed:
        scores = [r["score"] for r in completed]
        summary["aggregate"] = {
            "avg_answer_accuracy": sum(s.get("answer_accuracy", 0) for s in scores) / len(scores),
            "retrieval_hit_rate": sum(1 for s in scores if s.get("retrieval_hit")) / len(scores),
            "avg_overall": sum(s.get("overall", 0) for s in scores) / len(scores),
            "hallucination_flags": sum(1 for r in completed if r.get("guard_verdict") == "fail"),
        }

    results_dir = Path(__file__).parent / "results"
    results_dir.mkdir(exist_ok=True)
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    output_path = results_dir / f"eval_{date_str}.json"

    with open(output_path, "w") as f:
        json.dump(summary, f, indent=2, default=str)

    print(f"\nResults saved to {output_path}")
    if summary.get("aggregate"):
        agg = summary["aggregate"]
        print(f"Retrieval hit rate: {agg['retrieval_hit_rate']:.1%}")
        print(f"Average answer accuracy: {agg['avg_answer_accuracy']:.1%}")
        print(f"Hallucination flags: {agg['hallucination_flags']}/{len(completed)}")

    return summary


def main():
    parser = argparse.ArgumentParser(description="Run the knowledge repo evaluation suite")
    parser.add_argument("--verbose", "-v", action="store_true", help="Show per-question results")
    args = parser.parse_args()
    run_all_evals(verbose=args.verbose)


if __name__ == "__main__":
    main()
