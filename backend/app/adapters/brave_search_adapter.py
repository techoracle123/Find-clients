"""Official search-provider adapter (Brave Search API).

Requires BRAVE_SEARCH_API_KEY. Never scrapes search engine result pages.
Disabled honestly when no key is configured. Documents quotas via response headers.
"""
import os

from .base import AdapterResult, BaseAdapter, DiscoveredItem


class BraveSearchAdapter(BaseAdapter):
    adapter_type = "brave_search"

    def _api_key(self) -> str:
        return str(self.config.get("api_key") or os.environ.get("BRAVE_SEARCH_API_KEY") or "").strip()

    def _query(self) -> str:
        return str(self.config.get("query") or self.source.get("keywords") or "").strip()

    def _count(self) -> int:
        try:
            return max(1, min(20, int(self.config.get("count") or 10)))
        except (TypeError, ValueError):
            return 10

    def check(self) -> AdapterResult:
        if not self._api_key():
            return AdapterResult(ok=False, error="Not configured: BRAVE_SEARCH_API_KEY missing. Get a key at https://brave.com/search/api/ and set it in backend/.env")
        try:
            status, _ = self.fetch_with_retry(
                "https://api.search.brave.com/res/v1/web/search?q=health+check&count=1",
                headers={"Accept": "application/json", "X-Subscription-Token": self._api_key()},
            )
            if status == 401:
                return AdapterResult(ok=False, error="Brave API key rejected (401).", http_status=status)
            if status == 429:
                return AdapterResult(ok=False, error="Brave API quota exceeded (429). Wait for quota reset.", http_status=status)
            return AdapterResult(ok=(status == 200), error="" if status == 200 else f"HTTP {status}", http_status=status)
        except Exception as e:  # noqa: BLE001
            return AdapterResult(ok=False, error=str(e)[:500])

    def discover(self) -> AdapterResult:
        key = self._api_key()
        if not key:
            return AdapterResult(ok=False, error="Not configured: BRAVE_SEARCH_API_KEY missing.")
        query = self._query()
        if not query:
            return AdapterResult(ok=False, error="No query/keywords configured for search.")
        url = f"https://api.search.brave.com/res/v1/web/search?q={query}&count={self._count()}"
        try:
            import json
            status, text = self.fetch_with_retry(url, headers={"Accept": "application/json", "X-Subscription-Token": key})
            if status != 200:
                return AdapterResult(ok=False, error=f"HTTP {status}", http_status=status)
            data = json.loads(text)
            items: list[DiscoveredItem] = []
            for r in (data.get("web", {}).get("results") or []):
                title = str(r.get("title") or "")
                link = str(r.get("url") or "")
                desc = str(r.get("description") or "")
                if not link:
                    continue
                blob = f"{title} {desc}".lower()
                if "job vacancy" in blob or "we are hiring" in blob:
                    continue
                items.append(DiscoveredItem(title=title, url=link, snippet=desc[:1000], business_name=title))
            return AdapterResult(ok=True, items=items, http_status=status)
        except Exception as e:  # noqa: BLE001
            return AdapterResult(ok=False, error=str(e)[:500])
