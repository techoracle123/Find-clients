"""Adapter tests with mocked fetches. No real network calls — these are NOT live verification."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

FEED_XML = """<?xml version="1.0"?>
<rss version="2.0"><channel>
<item><title>Acme Bakery opens new branch</title><link>https://acmebakery.example</link>
<description>Acme Bakery launched a new branch in Kano.</description></item>
<item><title>Job Vacancy: Driver needed</title><link>https://jobs.example/2</link>
<description>We are hiring a driver. Job description inside. Apply now for this job.</description></item>
<item><title>Other news story</title><link>https://news.example/3</link>
<description>Unrelated article.</description></item>
</channel></rss>"""


def _source_row(**kw):
    row = {"id": 1, "adapter_type": "rss", "config": "{}", "timeout_sec": 5, "max_retries": 0,
           "rate_limit_per_min": 60, "keywords": "", "name": "test"}
    row.update(kw)
    return row


def test_rss_discovers_and_filters(fresh_db, monkeypatch):
    from app.adapters.rss_adapter import RssAdapter
    ad = RssAdapter(_source_row(config='{"feed_url": "https://feed.example/rss", "keywords": "bakery,driver"}', keywords="bakery,driver"))
    monkeypatch.setattr(ad, "fetch_with_retry", lambda url, headers=None: (200, FEED_XML))
    res = ad.discover()
    assert res.ok
    titles = [i.title for i in res.items]
    assert "Acme Bakery opens new branch" in titles
    assert not any("Job Vacancy" in t for t in titles)     # job postings excluded even when keyword-matched
    assert "Other news story" not in titles                # keyword filter applied
    assert res.items[0].url == "https://acmebakery.example"  # provenance: source URL kept


def test_rss_keyword_filter(fresh_db, monkeypatch):
    from app.adapters.rss_adapter import RssAdapter
    ad = RssAdapter(_source_row(config='{"feed_url": "https://feed.example/rss", "keywords": "bakery"}', keywords="bakery"))
    monkeypatch.setattr(ad, "fetch_with_retry", lambda url, headers=None: (200, FEED_XML))
    res = ad.discover()
    assert [i.title for i in res.items] == ["Acme Bakery opens new branch"]


def test_rss_http_error(fresh_db, monkeypatch):
    from app.adapters.rss_adapter import RssAdapter
    ad = RssAdapter(_source_row(config='{"feed_url": "https://feed.example/rss"}'))
    monkeypatch.setattr(ad, "fetch_with_retry", lambda url, headers=None: (500, ""))
    res = ad.discover()
    assert not res.ok and "500" in res.error


def test_rss_missing_config(fresh_db):
    from app.adapters.rss_adapter import RssAdapter
    res = RssAdapter(_source_row(config="{}")).discover()
    assert not res.ok and "feed_url" in res.error


def test_brave_without_key_disabled(fresh_db):
    from app.adapters.brave_search_adapter import BraveSearchAdapter
    ad = BraveSearchAdapter(_source_row(adapter_type="brave_search", config="{}"))
    res = ad.check()
    assert not res.ok
    assert "BRAVE_SEARCH_API_KEY" in res.error   # honest about config requirement
    res2 = ad.discover()
    assert not res2.ok


def test_brave_with_key_parses_results(fresh_db, monkeypatch):
    import json
    from app.adapters.brave_search_adapter import BraveSearchAdapter
    payload = json.dumps({"web": {"results": [
        {"title": "Rise Bakery", "url": "https://risebakery.example", "description": "Bakery in Kano"},
        {"title": "Job Vacancy", "url": "https://j.example", "description": "We are hiring now"},
    ]}})
    ad = BraveSearchAdapter(_source_row(adapter_type="brave_search",
                                        config='{"api_key": "k", "query": "bakery kano"}'))
    monkeypatch.setattr(ad, "fetch_with_retry", lambda url, headers=None: (200, payload))
    res = ad.discover()
    assert res.ok
    assert [i.title for i in res.items] == ["Rise Bakery"]


def test_manual_adapter(fresh_db, monkeypatch):
    from app.adapters.manual_adapter import ManualAdapter
    html = "<html><head><title>Nova Digital</title></head><body><p>Web design agency</p></body></html>"
    ad = ManualAdapter(_source_row(adapter_type="manual", config='{"url": "https://nova.example"}'))
    monkeypatch.setattr(ad, "fetch_with_retry", lambda url, headers=None: (200, html))
    res = ad.discover()
    assert res.ok and len(res.items) == 1
    assert res.items[0].url == "https://nova.example"


def test_directory_respects_robots(fresh_db, monkeypatch):
    from app.adapters import directory_adapter as da
    ad = da.DirectoryAdapter(_source_row(adapter_type="directory", config='{"listing_url": "https://dir.example/listing"}'))
    monkeypatch.setattr(da, "robots_allows", lambda url, timeout=10: False)
    monkeypatch.setattr(ad, "fetch_with_retry", lambda url, headers=None: (200, "<html></html>"))
    res = ad.discover()
    assert not res.ok
    assert "robots" in res.error.lower()


def test_directory_extracts_links(fresh_db, monkeypatch):
    from app.adapters import directory_adapter as da
    html = '''<html><body>
    <a href="/biz/acme-bakery">Acme Bakery</a>
    <a href="/biz/nova-digital">Nova Digital Agency</a>
    <a href="https://external.example/spam">External</a>
    <a href="/careers">Career opportunities</a>
    </body></html>'''
    ad = da.DirectoryAdapter(_source_row(adapter_type="directory", config='{"listing_url": "https://dir.example/listing"}'))
    monkeypatch.setattr(da, "robots_allows", lambda url, timeout=10: True)
    monkeypatch.setattr(ad, "fetch_with_retry", lambda url, headers=None: (200, html))
    res = ad.discover()
    assert res.ok
    names = [i.title for i in res.items]
    assert "Acme Bakery" in names and "Nova Digital Agency" in names
    assert not any(i.url.startswith("https://external.example") for i in res.items)  # same-host only
    assert not any("Career" in n for n in names)


def test_adapter_status_recorded(fresh_db, monkeypatch):
    from app.db import db_conn, init_db
    from app.adapters.rss_adapter import RssAdapter
    init_db()
    with db_conn() as conn:
        cur = conn.execute("INSERT INTO sources(name,adapter_type,config,created_at) VALUES('f','rss','{}',datetime('now'))")
        sid = cur.lastrowid
    ad = RssAdapter({"id": sid, "adapter_type": "rss", "config": '{"feed_url": "https://f.example"}',
                     "timeout_sec": 5, "max_retries": 0, "rate_limit_per_min": 60})
    ad.record_status(False, "boom")
    with db_conn() as conn:
        row = conn.execute("SELECT status,last_error FROM sources WHERE id=?", (sid,)).fetchone()
    assert row["status"] == "degraded" and row["last_error"] == "boom"
