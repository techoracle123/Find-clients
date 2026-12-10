"""Manual public-URL adapter — owner-submitted public URLs only."""
from ..extraction import extract_from_html
from .base import AdapterResult, BaseAdapter, DiscoveredItem


class ManualAdapter(BaseAdapter):
    adapter_type = "manual"

    def _url(self) -> str:
        return str(self.config.get("url") or "").strip()

    def check(self) -> AdapterResult:
        url = self._url()
        if not url:
            return AdapterResult(ok=False, error="url not configured")
        try:
            status, _ = self.fetch_with_retry(url)
            return AdapterResult(ok=(status == 200), error="" if status == 200 else f"HTTP {status}", http_status=status)
        except Exception as e:  # noqa: BLE001
            return AdapterResult(ok=False, error=str(e)[:500])

    def discover(self) -> AdapterResult:
        url = self._url()
        if not url:
            return AdapterResult(ok=False, error="url not configured")
        try:
            status, text = self.fetch_with_retry(url)
            if status != 200:
                return AdapterResult(ok=False, error=f"HTTP {status}", http_status=status)
            ext = extract_from_html(text, url)
            if ext.is_job_posting:
                return AdapterResult(ok=True, items=[], http_status=status)
            items = [DiscoveredItem(
                title=ext.business_name or url, url=url,
                snippet=ext.description[:1000], business_name=ext.business_name or url,
            )]
            return AdapterResult(ok=True, items=items, http_status=status)
        except Exception as e:  # noqa: BLE001
            return AdapterResult(ok=False, error=str(e)[:500])
