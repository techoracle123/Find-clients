"""Source-adapter architecture: availability checks, provenance, rate limits,
timeouts, bounded retries, deduplication, last-success/error status."""
import time
from dataclasses import dataclass, field
from typing import Any, Optional

from ..db import db_conn, now_iso
from ..http_client import make_client


@dataclass
class DiscoveredItem:
    title: str
    url: str
    snippet: str = ""
    published_at: str = ""
    business_name: str = ""
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class AdapterResult:
    ok: bool
    items: list[DiscoveredItem] = field(default_factory=list)
    error: str = ""
    http_status: int | None = None


class BaseAdapter:
    adapter_type = "base"

    def __init__(self, source_row: dict[str, Any]):
        self.source = source_row
        self.config: dict[str, Any] = _parse_json(source_row.get("config") or "{}")
        self.timeout = int(source_row.get("timeout_sec") or 15)
        self.max_retries = int(source_row.get("max_retries") or 2)
        self.rate_limit_per_min = int(source_row.get("rate_limit_per_min") or 6)
        self._last_fetch = 0.0

    def _throttle(self) -> None:
        if self.rate_limit_per_min <= 0:
            return
        gap = 60.0 / self.rate_limit_per_min
        wait = gap - (time.monotonic() - self._last_fetch)
        if wait > 0:
            time.sleep(wait)
        self._last_fetch = time.monotonic()

    def fetch_with_retry(self, url: str, headers: Optional[dict] = None) -> tuple[int, str]:
        """Bounded retries with backoff. Returns (status, text). Raises on final failure."""
        last_err: Exception | None = None
        for attempt in range(self.max_retries + 1):
            self._throttle()
            try:
                with make_client(self.timeout, headers=headers) as client:
                    resp = client.get(url)
                    return resp.status_code, resp.text
            except Exception as e:  # noqa: BLE001
                last_err = e
                if attempt < self.max_retries:
                    time.sleep(min(2 ** attempt, 8))
        raise last_err if last_err else RuntimeError("fetch failed")

    def check(self) -> AdapterResult:
        raise NotImplementedError

    def discover(self) -> AdapterResult:
        raise NotImplementedError

    def record_status(self, ok: bool, error: str = "") -> None:
        now = now_iso()
        with db_conn() as conn:
            if ok:
                conn.execute(
                    "UPDATE sources SET last_checked_at=?, last_success_at=?, last_error='', status='healthy' WHERE id=?",
                    (now, now, self.source["id"]),
                )
            else:
                conn.execute(
                    "UPDATE sources SET last_checked_at=?, last_error=?, last_error_at=?, status='degraded' WHERE id=?",
                    (now, error[:2000], now, self.source["id"]),
                )


def _parse_json(s: str) -> dict[str, Any]:
    import json
    try:
        v = json.loads(s or "{}")
        return v if isinstance(v, dict) else {}
    except Exception:
        return {}


def robots_allows(base_url: str, timeout: int = 10) -> bool:
    """Best-effort robots.txt check. Returns True if allowed or unknown (fail-open with note)."""
    from urllib.parse import urlparse
    try:
        from urllib.parse import urlparse
        parsed = urlparse(base_url)
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        from ..http_client import make_client
        with make_client(10) as client:
            resp = client.get(robots_url, headers={"User-Agent": "CLIENTHUNTER-AI/1.0"})
            if resp.status_code != 200:
                return True
            text = resp.text.lower()
            # Very conservative: if our UA is disallowed for /, respect it.
            if "user-agent: *" in text:
                for line in text.splitlines():
                    if line.strip().startswith("disallow: /") and line.strip() == "disallow: /":
                        return False
            return True
    except Exception:
        return True
