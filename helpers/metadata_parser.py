import re
from dataclasses import dataclass


@dataclass
class ParsedMetadata:
    team: str | None = None
    doc_type: str | None = None
    project: str | None = None
    year: str | None = None
    month: str | None = None
    version: int | None = None
    owner: str | None = None


DOCTYPE_MAP = {
    "EXPREADOUT": "experiment_readout",
    "ANALYSIS": "analysis",
    "DEEPDIVE": "deep_dive",
    "MODELEVAL": "model_evaluation",
    "DASHBOARD": "dashboard",
    "METRIC": "metric_definition",
    "PLAYBOOK": "playbook",
}

ONEDRIVE_PATTERN = re.compile(
    r"^(?P<team>[A-Z]+)-(?P<doctype>[A-Z]+)-(?P<project>[A-Za-z0-9]+)-"
    r"(?P<year>\d{4})-(?P<month>\d{2})-v(?P<version>\d+)\.(?P<ext>\w+)$"
)

CONFLUENCE_PATTERN = re.compile(
    r"^(?P<doctype>[A-Z]+)\s*\|\s*(?P<topic>.+?)\s*\|\s*"
    r"(?P<year>\d{4})-(?P<month>\d{2})\s*\|\s*(?P<owner>.+)$"
)


def parse_onedrive_filename(filename: str) -> ParsedMetadata:
    """Extract metadata from an OneDrive filename following naming conventions."""
    match = ONEDRIVE_PATTERN.match(filename)
    if not match:
        return ParsedMetadata()

    raw_type = match.group("doctype")
    return ParsedMetadata(
        team=match.group("team"),
        doc_type=DOCTYPE_MAP.get(raw_type, raw_type.lower()),
        project=_pascal_to_snake(match.group("project")),
        year=match.group("year"),
        month=match.group("month"),
        version=int(match.group("version")),
    )


def parse_confluence_title(title: str) -> ParsedMetadata:
    """Extract metadata from a Confluence page title following naming conventions."""
    match = CONFLUENCE_PATTERN.match(title)
    if not match:
        return ParsedMetadata()

    raw_type = match.group("doctype")
    return ParsedMetadata(
        doc_type=DOCTYPE_MAP.get(raw_type, raw_type.lower()),
        project=_title_to_snake(match.group("topic")),
        year=match.group("year"),
        month=match.group("month"),
        owner=match.group("owner").strip(),
    )


def validate_onedrive_filename(filename: str) -> tuple[bool, str]:
    """Check if a filename follows the naming convention. Returns (valid, message)."""
    if ONEDRIVE_PATTERN.match(filename):
        return True, "Valid"

    parts = filename.rsplit(".", 1)
    if len(parts) != 2:
        return False, "Missing file extension"

    name = parts[0]
    segments = name.split("-")

    if len(segments) < 5:
        return False, (
            f"Expected format: TEAM-DOCTYPE-Project-YYYY-MM-vN.ext, "
            f"got {len(segments)} segments"
        )

    if segments[1] not in DOCTYPE_MAP:
        return False, (
            f"Unknown document type '{segments[1]}'. "
            f"Valid types: {', '.join(DOCTYPE_MAP.keys())}"
        )

    return False, "Filename does not match expected pattern"


def validate_confluence_title(title: str) -> tuple[bool, str]:
    """Check if a Confluence title follows the naming convention."""
    if CONFLUENCE_PATTERN.match(title):
        return True, "Valid"

    parts = [p.strip() for p in title.split("|")]
    if len(parts) != 4:
        return False, (
            f"Expected format: DOCTYPE | Topic | YYYY-MM | Owner, "
            f"got {len(parts)} parts"
        )

    if parts[0] not in DOCTYPE_MAP:
        return False, (
            f"Unknown document type '{parts[0]}'. "
            f"Valid types: {', '.join(DOCTYPE_MAP.keys())}"
        )

    return False, "Title does not match expected pattern"


def _pascal_to_snake(name: str) -> str:
    s = re.sub(r"([A-Z])", r"_\1", name).lower().strip("_")
    return re.sub(r"_+", "_", s)


def _title_to_snake(title: str) -> str:
    s = title.lower().strip()
    s = re.sub(r"[^a-z0-9\s]", "", s)
    s = re.sub(r"\s+", "_", s)
    return s
