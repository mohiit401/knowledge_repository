"""Post-generation hook — runs the hallucination guard on generated responses."""

from agents.guard import apply_guard, verify_response


def run_hallucination_check(
    response_text: str,
    chunks: list[tuple[dict, float]],
) -> dict:
    """Run the hallucination guard and return the modified response.

    Returns:
        dict with: response (str), guard_result (dict), modified (bool)
    """
    guard_result = verify_response(response_text, chunks)

    if guard_result.get("verdict") == "pass":
        return {
            "response": response_text,
            "guard_result": guard_result,
            "modified": False,
        }

    modified_response = apply_guard(response_text, guard_result)
    return {
        "response": modified_response,
        "guard_result": guard_result,
        "modified": True,
    }
