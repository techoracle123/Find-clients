"""RSS/Atom adapter — zero-cost, no key. Also powers announcement/launch feeds
and public-request feeds via keyword filtering. Job postings are excluded."""
import feedparser

from .base import AdapterResult, BaseAdapter, DiscoveredItem


class RssAdapter(BaseAdapter):
    adapter_type = "rss"

    def _feed_url(self) -> str:
        return str(self.config.get("feed_url") or "").strip()

    def check(self) -> AdapterResult:
        url = self._feed_url()
        if not url:
            return AdapterResult(ok=False, error="feed_url not configured")
        try:
            status, text = self.fetch_with_retry(url)
            if status != 200:
                return AdapterResult(ok=False, error=f"HTTP {status}", http_status=status)
            parsed = feedparser.parse(text)
            if parsed.bozo and not parsed.entries:
                return AdapterResult(ok=False, error="Feed parse failed: no entries")
            return AdapterResult(ok=True, http_status=status)
        except Exception as e:  # noqa: BLE001
            return AdapterResult(ok=False, error=str(e)[:500])

    def discover(self) -> AdapterResult:
        url = self._feed_url()
        if not url:
            return AdapterResult(ok=False, error="feed_url not configured")
        try:
            status, text = self.fetch_with_retry(url)
            if status != 200:
                return AdapterResult(ok=False, error=f"HTTP {status}", http_status=status)
            parsed = feedparser.parse(text)
            keywords = [k.strip().lower() for k in str(self.config.get("keywords") or self.source.get("keywords") or "").split(",") if k.strip()]
            items: list[DiscoveredItem] = []
            for entry in parsed.entries[:50]:
                title = (entry.get("title") or "").strip()
                link = (entry.get("link") or "").strip()
                summary = (entry.get("summary") or entry.get("description") or "").strip()
                if not link:
                    continue
                blob = f"{title} {summary}".lower()
                if keywords and not any(k in blob for k in keywords):
                    continue
                # Exclude ordinary job vacancies from primary prospect pipeline
                if "job vacancy" in blob or "we are hiring" in blob:
                    continue
                items.append(DiscoveredItem(
                    title=title, url=link, snippet=summary[:1000],
                    published_at=str(entry.get("published") or ""),
                    business_name=title,
                ))
            return AdapterResult(ok=True, items=items, http_status=status)
        except Exception as e:  # noqa: BLE001
            return AdapterResult(ok=False, error=str(e)[:500])
