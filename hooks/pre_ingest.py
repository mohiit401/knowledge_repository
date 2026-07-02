"""Pre-ingestion hook — validates naming conventions and checks for duplicates."""

from pathlib import Path

from helpers.dedup import check_exact_duplicate
from helpers.metadata_parser import validate_confluence_title, validate_onedrive_filename


def validate_before_ingest(source: str, identifier: str, text: str | None = None) -> dict:
    """Run pre-ingestion checks.

    Args:
        source: "confluence" or "onedrive"
        identifier: Page title (Confluence) or filename (OneDrive)
        text: Document text content for dedup check (optional)

    Returns:
        dict with: valid (bool), warnings (list), errors (list), skip (bool)
    """
    result = {"valid": True, "warnings": [], "errors": [], "skip": False}

    if source == "confluence":
        valid, msg = validate_confluence_title(identifier)
        if not valid:
            result["warnings"].append(f"Naming convention: {msg}")
    elif source == "onedrive":
        valid, msg = validate_onedrive_filename(identifier)
        if not valid:
            result["warnings"].append(f"Naming convention: {msg}")

    if text:
        dupe_id = check_exact_duplicate(text)
        if dupe_id:
            result["skip"] = True
            result["warnings"].append(f"Exact duplicate of {dupe_id}")

    return result
