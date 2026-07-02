"""Index update hook — triggers the evaluation suite after a reindex."""

import subprocess
import sys
from pathlib import Path


def run_post_index_evals(verbose: bool = False) -> dict:
    """Run the golden question evaluation suite after an index update.

    Returns:
        dict with: success (bool), output (str), return_code (int)
    """
    eval_script = Path(__file__).parent.parent / "evals" / "run_evals.py"

    cmd = [sys.executable, str(eval_script)]
    if verbose:
        cmd.append("--verbose")

    result = subprocess.run(cmd, capture_output=True, text=True, cwd=str(eval_script.parent.parent))

    return {
        "success": result.returncode == 0,
        "output": result.stdout,
        "errors": result.stderr,
        "return_code": result.returncode,
    }
