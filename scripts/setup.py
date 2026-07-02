"""First-time setup — install dependencies, initialize databases."""

import subprocess
import sys
from pathlib import Path


def main():
    root = Path(__file__).parent.parent
    print("Knowledge Repository — First-Time Setup\n")

    # Step 1: Install dependencies
    print("1. Installing Python dependencies...")
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "-r", str(root / "requirements.txt")],
        check=True,
    )
    print("   Done.\n")

    # Step 2: Create data directories
    print("2. Creating data directories...")
    for d in ["data/vector_store", "data/bm25_index", "data/raw_docs", "evals/results"]:
        (root / d).mkdir(parents=True, exist_ok=True)
        print(f"   Created {d}/")
    print()

    # Step 3: Initialize ChromaDB
    print("3. Initializing ChromaDB...")
    import chromadb
    import yaml

    settings_path = root / "config" / "settings.yaml"
    with open(settings_path) as f:
        settings = yaml.safe_load(f)

    client = chromadb.PersistentClient(path=settings["vector_store"]["persist_directory"])
    client.get_or_create_collection(settings["vector_store"]["collection_name"])
    print(f"   Collection '{settings['vector_store']['collection_name']}' ready.\n")

    # Step 4: Initialize BM25 index
    print("4. Initializing BM25 index...")
    sys.path.insert(0, str(root))
    from helpers.bm25_index import BM25Index
    bm25 = BM25Index(index_dir=settings["bm25"]["index_directory"])
    bm25.build([])
    print("   Empty BM25 index created.\n")

    # Step 5: Check for API keys
    print("5. Checking environment...")
    import os
    missing = []
    if not os.environ.get("ANTHROPIC_API_KEY"):
        missing.append("ANTHROPIC_API_KEY")
    if not os.environ.get("OPENAI_API_KEY"):
        missing.append("OPENAI_API_KEY")

    if missing:
        print(f"   WARNING: Missing environment variables: {', '.join(missing)}")
        print("   Set these in a .env file or your shell environment.")
    else:
        print("   All required API keys found.")
    print()

    print("Setup complete! Next steps:")
    print("  1. Set API keys in .env (ANTHROPIC_API_KEY, OPENAI_API_KEY)")
    print("  2. Ingest documents: python agents/ingestor.py --source confluence --page-id <id>")
    print("  3. Test a query: python scripts/run_query.py 'your question'")
    print("  4. Run evals: python evals/run_evals.py")


if __name__ == "__main__":
    main()
