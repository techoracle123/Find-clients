"""Adapter registry."""
from typing import Any, Type

from .base import BaseAdapter
from .brave_search_adapter import BraveSearchAdapter
from .directory_adapter import DirectoryAdapter
from .manual_adapter import ManualAdapter
from .rss_adapter import RssAdapter

REGISTRY: dict[str, Type[BaseAdapter]] = {
    RssAdapter.adapter_type: RssAdapter,
    ManualAdapter.adapter_type: ManualAdapter,
    DirectoryAdapter.adapter_type: DirectoryAdapter,
    BraveSearchAdapter.adapter_type: BraveSearchAdapter,
}

ADAPTER_INFO = [
    {"type": "rss", "name": "RSS/Atom feed", "cost": "free", "key_required": False,
     "description": "Monitor any public RSS/Atom feed (news, announcements, launch platforms, public service requests). Keyword filtering; job vacancies excluded."},
    {"type": "manual", "name": "Manual public URL", "cost": "free", "key_required": False,
     "description": "Owner-submitted public URL to research as a business candidate."},
    {"type": "directory", "name": "Public business directory", "cost": "free", "key_required": False,
     "description": "Owner-configured public directory listing page. Owner must confirm the directory's terms permit automated access; robots.txt is always respected."},
    {"type": "brave_search", "name": "Brave Search API", "cost": "free tier + paid", "key_required": True,
     "description": "Official search API (https://brave.com/search/api/). Requires BRAVE_SEARCH_API_KEY. Disabled without a valid key."},
]

# Honest starter templates — clicking one fills the add-source form; nothing is
# enabled automatically and each keeps its terms/robots warning visible.
PRESETS = [
    {
        "label": "Google News RSS search (Nigeria)",
        "adapter_type": "rss",
        "feed_url": "https://news.google.com/rss/search?q={keywords}&hl=en-NG&gl=NG&ceid=NG:en",
        "note": "Replace {keywords} (or keep the placeholder — the form fills it from your keywords). Leave the keywords field empty: the URL already filters. Confirm the provider's terms suit your use; keep the schedule conservative.",
    },
    {
        "label": "Google News RSS search (international, en-US)",
        "adapter_type": "rss",
        "feed_url": "https://news.google.com/rss/search?q={keywords}&hl=en-US&gl=US&ceid=US:en",
        "note": "Same pattern for international markets. Replace {keywords}. Leave the keywords field empty.",
    },
    {
        "label": "Any public RSS/Atom feed",
        "adapter_type": "rss",
        "feed_url": "",
        "note": "News sites, launch platforms, or announcement boards that publish feeds. Job vacancies are excluded automatically.",
    },
]


def build_adapter(source_row: dict[str, Any]) -> BaseAdapter:
    t = str(source_row.get("adapter_type") or "")
    cls = REGISTRY.get(t)
    if cls is None:
        raise ValueError(f"Unknown adapter type: {t}")
    return cls(source_row)
