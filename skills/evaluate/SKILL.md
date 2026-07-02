# Skill: Run Evaluations

## When to Use
After re-indexing, adding new documents, or on a weekly schedule to track system accuracy.

## Steps

1. **Run the full evaluation suite:**
   ```bash
   python evals/run_evals.py
   ```

2. **Run with verbose output (per-question details):**
   ```bash
   python evals/run_evals.py --verbose
   ```

3. **Review results** — Results are saved to `evals/results/eval_YYYY-MM-DD.json`. Key metrics:
   - **Retrieval hit rate**: Did the right document land in the top-5?
   - **Answer accuracy**: Did the response contain the expected facts?
   - **Hallucination flags**: How often did the guard flag unsupported claims?
   - **Decline accuracy**: When the system said "I don't know," was it right to?

4. **Add new golden questions** — Edit `evals/golden_questions.yaml` to add test cases:
   ```yaml
   - id: "gq-009"
     question: "Your question here"
     expected_answer_contains:
       - "expected term 1"
       - "expected term 2"
     expected_source: "doc-XXX"
     expected_owner: "Owner Name"
   ```

5. **For questions that should decline:**
   ```yaml
   - id: "gq-010"
     question: "Something not in the knowledge base"
     expected_behavior: "should_decline"
     expected_response_contains:
       - "don't have enough information"
   ```

## Target Metrics
- Retrieval hit rate: > 90%
- Answer accuracy: > 85%
- Hallucination rate: < 5%
