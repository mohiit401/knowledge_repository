"""Scoring logic for evaluation — checks retrieval accuracy and answer quality."""


def score_response(
    test_case: dict,
    response_text: str,
    chunks: list[tuple[dict, float]],
) -> dict:
    """Score a response against a golden question test case.

    Returns dict with: retrieval_hit, answer_accuracy, decline_correct, overall
    """
    result = {}

    expected_source = test_case.get("expected_source")
    if expected_source:
        retrieved_doc_ids = set()
        for chunk, _score in chunks:
            meta = chunk.get("metadata", {})
            retrieved_doc_ids.add(meta.get("doc_id", ""))
        result["retrieval_hit"] = expected_source in retrieved_doc_ids
    else:
        result["retrieval_hit"] = True

    expected_behavior = test_case.get("expected_behavior")
    if expected_behavior == "should_decline":
        decline_phrases = [
            "don't have enough information",
            "no relevant documents",
            "not confident",
            "cannot answer",
            "I'm not sure",
        ]
        declined = any(phrase.lower() in response_text.lower() for phrase in decline_phrases)
        result["decline_correct"] = declined
        result["answer_accuracy"] = 1.0 if declined else 0.0
    else:
        expected_contains = test_case.get("expected_answer_contains", [])
        if expected_contains:
            matches = sum(
                1 for term in expected_contains
                if term.lower() in response_text.lower()
            )
            result["answer_accuracy"] = matches / len(expected_contains)
        else:
            result["answer_accuracy"] = 1.0 if response_text.strip() else 0.0

    expected_owner = test_case.get("expected_owner")
    if expected_owner:
        result["owner_cited"] = expected_owner.lower() in response_text.lower()

    weights = {"retrieval_hit": 0.3, "answer_accuracy": 0.7}
    result["overall"] = (
        weights["retrieval_hit"] * (1.0 if result.get("retrieval_hit") else 0.0)
        + weights["answer_accuracy"] * result.get("answer_accuracy", 0.0)
    )

    return result
