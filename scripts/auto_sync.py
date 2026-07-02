"""Auto-sync — scans Confluence and OneDrive for new/updated docs and ingests them.

Runs at most once per calendar day. Stores the last sync date in
data/.last_sync so repeated invocations on the same day are no-ops.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

LAST_SYNC_PATH = Path(__file__).parent.parent / "data" / ".last_sync"


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _already_synced_today() -> bool:
    if not LAST_SYNC_PATH.exists():
        return False
    stored = LAST_SYNC_PATH.read_text().strip()
    return stored == _today()


def _mark_synced():
    LAST_SYNC_PATH.write_text(_today())


def auto_sync() -> dict:
    """Scan sources and ingest any new or updated documents.

    Returns summary dict with counts.
    """
    import yaml
    from helpers.confluence_client import ConfluenceClient
    from agents.ingestor import ingest_confluence_page, ingest_onedrive_file

    root = Path(__file__).parent.parent

    sources_path = root / "config" / "sources.yaml"
    with open(sources_path) as f:
        sources = yaml.safe_load(f)

    metadata_path = root / "metadata" / "metadata_index.yaml"
    with open(metadata_path) as f:
        metadata_index = yaml.safe_load(f) or {"documents": []}

    existing_source_ids = {}
    for d in metadata_index.get("documents", []):
        existing_source_ids[d.get("source_id", "")] = d

    summary = {"new": 0, "updated": 0, "skipped": 0, "errors": 0, "details": []}

    # --- Confluence ---
    confluence_config = sources.get("confluence", {})
    if confluence_config.get("spaces"):
        print("[auto_sync] Scanning Confluence...")
        try:
            client = ConfluenceClient()
            for space in confluence_config["spaces"]:
                pages = client.get_space_pages(space["key"])
                for page in pages:
                    source_id = f"confluence-page-{page['page_id']}"
                    existing = existing_source_ids.get(source_id)

                    if existing:
                        page_updated = page.get("updated_at", "")
                        existing_updated = existing.get("updated_at", "")
                        if page_updated and page_updated > existing_updated:
                            print(f"  UPDATE: {page['title']}")
                            try:
                                ingest_confluence_page(page["page_id"])
                                summary["updated"] += 1
                                summary["details"].append({"action": "updated", "title": page["title"]})
                            except Exception as e:
                                print(f"  ERROR ingesting {page['title']}: {e}")
                                summary["errors"] += 1
                        else:
                            summary["skipped"] += 1
                    else:
                        print(f"  NEW: {page['title']}")
                        try:
                            ingest_confluence_page(page["page_id"])
                            summary["new"] += 1
                            summary["details"].append({"action": "new", "title": page["title"]})
                        except Exception as e:
                            print(f"  ERROR ingesting {page['title']}: {e}")
                            summary["errors"] += 1
        except Exception as e:
            print(f"  Confluence scan failed: {e}")
            summary["errors"] += 1

    # --- OneDrive (local raw_docs mirror) ---
    onedrive_config = sources.get("onedrive", {})
    if onedrive_config.get("base_paths"):
        print("[auto_sync] Scanning OneDrive paths...")
        valid_extensions = set(onedrive_config.get("file_types", [".docx", ".pptx", ".pdf", ".xlsx"]))
        raw_docs_dir = root / "data" / "raw_docs"

        if raw_docs_dir.exists():
            for file_path in raw_docs_dir.rglob("*"):
                if not file_path.is_file():
                    continue
                if file_path.suffix.lower() not in valid_extensions:
                    continue

                source_id = f"onedrive-{file_path.name}"
                if source_id in existing_source_ids:
                    summary["skipped"] += 1
                    continue

                print(f"  NEW: {file_path.name}")
                try:
                    ingest_onedrive_file(str(file_path))
                    summary["new"] += 1
                    summary["details"].append({"action": "new", "title": file_path.name})
                except Exception as e:
                    print(f"  ERROR ingesting {file_path.name}: {e}")
                    summary["errors"] += 1

    return summary


def main():
    if _already_synced_today():
        print(f"[auto_sync] Already synced today ({_today()}). Skipping.")
        return

    print(f"[auto_sync] Starting daily sync — {_today()}")
    summary = auto_sync()
    _mark_synced()

    print(f"\n[auto_sync] Done. {summary['new']} new, {summary['updated']} updated, "
          f"{summary['skipped']} unchanged, {summary['errors']} errors.")

    if summary["details"]:
        print("\nIngested:")
        for d in summary["details"]:
            print(f"  [{d['action'].upper()}] {d['title']}")


if __name__ == "__main__":
    main()
