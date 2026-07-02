import os

from atlassian import Confluence
from bs4 import BeautifulSoup


class ConfluenceClient:
    def __init__(self):
        self.base_url = os.environ.get("CONFLUENCE_URL", "")
        self.client = Confluence(
            url=self.base_url,
            username=os.environ.get("CONFLUENCE_EMAIL", ""),
            password=os.environ.get("CONFLUENCE_API_TOKEN", ""),
            cloud=True,
        )

    def get_page_content(self, page_id: str) -> dict:
        """Fetch a Confluence page and return its content as plain text with metadata."""
        page = self.client.get_page_by_id(
            page_id,
            expand="body.storage,version,history",
        )

        html_content = page["body"]["storage"]["value"]
        text = self._html_to_text(html_content)

        return {
            "page_id": page_id,
            "title": page["title"],
            "text": text,
            "version": page["version"]["number"],
            "created_by": page.get("history", {}).get("createdBy", {}).get("displayName", "Unknown"),
            "created_at": page.get("history", {}).get("createdDate", ""),
            "updated_at": page["version"].get("when", ""),
            "url": f"{self.base_url}/wiki/spaces/{page.get('space', {}).get('key', '')}/pages/{page_id}",
        }

    def get_space_pages(self, space_key: str, limit: int = 500) -> list[dict]:
        """List all pages in a Confluence space."""
        pages = self.client.get_all_pages_from_space(
            space_key,
            start=0,
            limit=limit,
            expand="version,history",
        )

        return [
            {
                "page_id": str(page["id"]),
                "title": page["title"],
                "version": page["version"]["number"],
                "updated_at": page["version"].get("when", ""),
            }
            for page in pages
        ]

    def _html_to_text(self, html: str) -> str:
        """Convert Confluence storage format HTML to plain text."""
        soup = BeautifulSoup(html, "html.parser")

        for table in soup.find_all("table"):
            rows = table.find_all("tr")
            table_text = []
            for row in rows:
                cells = row.find_all(["td", "th"])
                row_text = " | ".join(cell.get_text(strip=True) for cell in cells)
                table_text.append(row_text)
            table.replace_with("\n".join(table_text) + "\n")

        return soup.get_text(separator="\n", strip=True)
