"""Generic public business-directory adapter.

Only fetches owner-configured public listing URLs, respects robots.txt,
uses conservative rate limits and bounded retries, and excludes job postings.
IMPORTANT: The owner must confirm that the directory's terms permit automated
access before enabling a source. The adapter refuses to run when robots.txt
disallows the path.
"""
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from .base import AdapterResult, BaseAdapter, DiscoveredItem, robots_allows


class DirectoryAdapter(BaseAdapter):
    adapter_type = "directory"

    def _listing_url(self) -> str:
        return str(self.config.get("listing_url") or "").strip()

    def check(self) -> AdapterResult:
        url = self._listing_url()
        if not url:
            return AdapterResult(ok=False, error="listing_url not configured")
        if not robots_allows(url):
            return AdapterResult(ok=False, error="robots.txt disallows access to this directory; source refused")
        try:
            status, _ = self.fetch_with_retry(url)
            return AdapterResult(ok=(status == 200), error="" if status == 200 else f"HTTP {status}", http_status=status)
        except Exception as e:  # noqa: BLE001
            return AdapterResult(ok=False, error=str(e)[:500])

    def discover(self) -> AdapterResult:
        url = self._listing_url()
        if not url:
            return AdapterResult(ok=False, error="listing_url not configured")
        if not robots_allows(url):
            return AdapterResult(ok=False, error="robots.txt disallows access; source refused")
        try:
            status, text = self.fetch_with_retry(url)
            if status != 200:
                return AdapterResult(ok=False, error=f"HTTP {status}", http_status=status)
            soup = BeautifulSoup(text, "html.parser")
            keywords = [k.strip().lower() for k in str(self.config.get("keywords") or self.source.get("keywords") or "").split(",") if k.strip()]
            host = urlparse(url).netloc.lower().removeprefix("www.")
            items: list[DiscoveredItem] = []
            seen: set[str] = set()
            for a in soup.find_all("a", href=True):
                href = urljoin(url, str(a["href"]))
                if urlparse(href).netloc.lower().removeprefix("www.") != host:
                    continue
                if href in seen:
                    continue
                seen.add(href)
                title = a.get_text(" ", strip=True)
                if not title or len(title) < 3:
                    continue
                blob = title.lower()
                if keywords and not any(k in blob for k in keywords):
                    continue
                if "job vacancy" in blob or "we are hiring" in blob or "career" in blob:
                    continue
                items.append(DiscoveredItem(title=title, url=href, business_name=title))
                if len(items) >= 30:
                    break
            return AdapterResult(ok=True, items=items, http_status=status)
        except Exception as e:  # noqa: BLE001
            return AdapterResult(ok=False, error=str(e)[:500])
