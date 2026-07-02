"""Incremental update — detect and ingest new or changed documents."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import yaml

from agents.ingestor import ingest_confluence_page, ingest_onedrive_file
from helpers.confluence_client import ConfluenceClient


def incremental_update():
    """Scan sources for new or updated documents and ingest them."""
    root = Path(__file__).parent.parent

    sources_path = root / "config" / "sources.yaml"
    with open(sources_path) as f:
        sources = yaml.safe_load(f)

    metadata_path = root / "metadata" / "metadata_index.yaml"
    with open(metadata_path) as f:
        metadata_index = yaml.safe_load(f) or {"documents": []}

    existing_source_ids = {
        d.get("source_id"): d
        for d in metadata_index.get("documents", [])
    }

    new_count = 0
    updated_count = 0
    skipped_count = 0
    error_count = 0

    # Check Confluence spaces
    confluence_config = sources.get("confluence", {})
    if confluence_config:
        print("Checking Confluence for updates...")
        try:
            client = ConfluenceClient()
            for space in confluence_config.get("spaces", []):
                pages = client.get_space_pages(space["key"])
                for page in pages:
                    source_id = f"confluence-page-{page['page_id']}"
                    existing = existing_source_ids.get(source_id)

                    if existing:
                        if page.get("updated_at", "") > existing.get("updated_at", ""):
                            print(f"  UPDATE: {page['title']}")
                            try:
                                ingest_confluence_page(page["page_id"])
                                updated_count += 1
                            except Exception as e:
                                print(f"  ERROR: {e}")
                                error_count += 1
                        else:
                            skipped_count += 1
                    else:
                        print(f"  NEW: {page['title']}")
                        try:
                            ingest_confluence_page(page["page_id"])
                            new_count += 1
                        except Exception as e:
                            print(f"  ERROR: {e}")
                            error_count += 1
        except Exception as e:
            print(f"  Confluence check failed: {e}")

    # Check OneDrive paths
    onedrive_config = sources.get("onedrive", {})
    if onedrive_config:
        print("\nChecking OneDrive for updates...")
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
                    skipped_count += 1
                    continue

                print(f"  NEW: {file_path.name}")
                try:
                    ingest_onedrive_file(str(file_path))
                    new_count += 1
                except Exception as e:
                    print(f"  ERROR: {e}")
                    error_count += 1

    print(f"\nDone. {new_count} new, {updated_count} updated, "
          f"{skipped_count} unchanged, {error_count} errors.")


if __name__ == "__main__":
    incremental_update()
