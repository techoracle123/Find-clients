"""Website research: fetch + analyse a business website (permitted access only)."""
import ipaddress
import logging
import re
import socket
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

import httpx

from app.config import settings

log = logging.getLogger(__name__)


class _Parser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""
        self._in_title = False
        self.links = []
        self.forms = 0
        self.has_viewport = False
        self.has_mailto = False
        self.has_tel = False
        self.public_emails = []
        self.public_phones = []
        self.social = []
        self.images = 0
        self.text_parts = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "title":
            self._in_title = True
        elif tag == "a":
            href = d.get("href", "")
            if href:
                self.links.append(href)
                if href.startswith("mailto:"):
                    self.has_mailto = True
                    email = href[7:].split("?", 1)[0].strip()
                    if "@" in email and len(email) <= 300:
                        self.public_emails.append(email)
                if href.startswith("tel:"):
                    self.has_tel = True
                    phone = href[4:].split("?", 1)[0].strip()
                    if phone and len(phone) <= 120:
                        self.public_phones.append(phone)
                for s in ["facebook", "instagram", "linkedin", "twitter", "x.com", "youtube", "tiktok"]:
                    if s in href:
                        self.social.append(href)
        elif tag == "form":
            self.forms += 1
        elif tag == "meta" and d.get("name", "").lower() == "viewport":
            self.has_viewport = True
        elif tag == "img":
            self.images += 1

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data.strip()
        if len(self.text_parts) < 200:
            self.text_parts.append(data.strip())


def _validate_public_url(url: str) -> None:
    """Reject non-web schemes and obvious private/local targets before outbound requests."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Only public HTTP/HTTPS website URLs are supported.")
    host = parsed.hostname.lower().rstrip(".")
    if host in {"localhost", "localhost.localdomain"} or host.endswith((".localhost", ".local", ".internal")):
        raise ValueError("Local or internal hostnames are blocked for safety.")
    try:
        addresses = {item[4][0] for item in socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)}
    except socket.gaierror as exc:
        raise ValueError("Website hostname could not be resolved.") from exc
    if not addresses or any(not ipaddress.ip_address(address).is_global for address in addresses):
        raise ValueError("Private, loopback, link-local, or reserved IP destinations are blocked.")


def analyse_website(url: str) -> dict:
    """Return a structured website analysis. Never raises — returns error info."""
    result = {
        "url": url, "reachable": False, "status_code": None, "title": "",
        "has_viewport": False, "forms": 0, "has_mailto": False, "has_tel": False,
        "public_emails": [], "public_phones": [], "social_links": [], "link_count": 0, "image_count": 0,
        "uses_https": False, "page_size_kb": 0, "error": "",
        "findings": [],
    }
    if not url:
        result["error"] = "No website URL supplied."
        result["findings"].append({"finding": "No official website recorded", "confidence": "unknown",
                                   "evidence": "No URL in prospect record", "impact": "Customers cannot find services online.",
                                   "recommendation": "Confirm whether the business operates without a website."})
        return result
    if not url.startswith("http"):
        url = "https://" + url
        result["url"] = url
    result["uses_https"] = url.startswith("https://")
    try:
        with httpx.Client(timeout=settings.research_timeout, follow_redirects=False,
                         headers={"User-Agent": "CLIENTHUNTER-AI research/1.0 (local business research)"}) as client:
            current_url = url
            for _ in range(6):
                _validate_public_url(current_url)
                resp = client.get(current_url)
                if resp.status_code not in (301, 302, 303, 307, 308):
                    break
                location = resp.headers.get("location")
                if not location:
                    break
                current_url = urljoin(current_url, location)
            else:
                raise ValueError("Too many website redirects.")
        result["url"] = current_url
        result["uses_https"] = current_url.startswith("https://")
        result["status_code"] = resp.status_code
        result["reachable"] = resp.status_code < 400
        result["page_size_kb"] = round(len(resp.content) / 1024, 1)
        if not result["reachable"]:
            result["error"] = f"HTTP {resp.status_code}"
            result["findings"].append({"finding": f"Website returned HTTP {resp.status_code}",
                                       "confidence": "verified", "evidence": f"GET {url} -> {resp.status_code}",
                                       "impact": "Visitors may be unable to reach the business online.",
                                       "recommendation": "Investigate whether the site is down or moved."})
            return result
        p = _Parser()
        try:
            p.feed(resp.text)
        except Exception:
            pass
        result.update({
            "title": p.title[:200], "has_viewport": p.has_viewport, "forms": p.forms,
            "has_mailto": p.has_mailto, "has_tel": p.has_tel,
            "public_emails": sorted(set(p.public_emails))[:10],
            "public_phones": sorted(set(p.public_phones))[:10],
            "social_links": sorted(set(p.social))[:8], "link_count": len(p.links),
            "image_count": p.images,
        })
        # Evidence-based findings
        if not p.has_viewport:
            result["findings"].append({"finding": "No mobile viewport meta tag detected",
                                       "confidence": "verified", "evidence": "Homepage HTML lacks viewport meta",
                                       "impact": "Mobile experience may be poor.",
                                       "recommendation": "Responsive redesign."})
        if p.forms == 0 and not p.has_mailto and not p.has_tel:
            result["findings"].append({"finding": "No enquiry form, email link or phone link detected on homepage",
                                       "confidence": "verified", "evidence": "Parsed homepage for form/mailto/tel",
                                       "impact": "Enquiry journey may be weak.",
                                       "recommendation": "Add clear contact/enquiry flow."})
        if not result["uses_https"]:
            result["findings"].append({"finding": "Website does not use HTTPS",
                                       "confidence": "verified", "evidence": f"URL scheme is http",
                                       "impact": "Trust and security concern for visitors.",
                                       "recommendation": "Migrate to HTTPS."})
        if p.title:
            result["findings"].append({"finding": f"Page title: {p.title[:120]}",
                                       "confidence": "verified", "evidence": "<title> tag",
                                       "impact": "Used for SEO/social context.", "recommendation": "Review title for clarity."})
        else:
            result["findings"].append({"finding": "No page title detected",
                                       "confidence": "verified", "evidence": "Missing <title>",
                                       "impact": "Poor search/social presentation.",
                                       "recommendation": "Add descriptive title."})
        if p.public_emails:
            result["findings"].append({"finding": "Public email contact link found on the business website",
                                       "confidence": "verified", "evidence": ", ".join(sorted(set(p.public_emails))[:5]),
                                       "impact": "A published business contact route is available.",
                                       "recommendation": "Confirm this is the appropriate business channel before outreach."})
        if p.public_phones:
            result["findings"].append({"finding": "Public phone contact link found on the business website",
                                       "confidence": "verified", "evidence": ", ".join(sorted(set(p.public_phones))[:5]),
                                       "impact": "A published business contact route is available.",
                                       "recommendation": "Confirm this is the appropriate business channel before outreach."})
        if not result["findings"]:
            result["findings"].append({"finding": "Basic website checks passed",
                                       "confidence": "verified", "evidence": "Viewport, contact routes present",
                                       "impact": "No obvious digital problem from automated checks.",
                                       "recommendation": "Manual UX review recommended before outreach."})
    except httpx.TimeoutException:
        result["error"] = "Request timed out."
        result["findings"].append({"finding": "Website research timed out",
                                   "confidence": "unknown", "evidence": f"Fetch timeout for {url}; cause is unknown",
                                   "impact": "Website could not be assessed from this attempt.",
                                   "recommendation": "Retry research later."})
    except Exception as e:
        result["error"] = str(e)[:300]
        result["findings"].append({"finding": f"Website could not be assessed: {str(e)[:120]}",
                                   "confidence": "unknown", "evidence": f"Research request for {url} failed or was blocked",
                                   "impact": "No conclusion about the business website can be made.",
                                   "recommendation": "Verify the correct website URL."})
    return result


def extract_public_contacts(analysis: dict) -> dict:
    """Extract only publicly visible contact signals (never guess emails)."""
    return {
        "has_email_link": analysis.get("has_mailto", False),
        "has_phone_link": analysis.get("has_tel", False),
        "public_emails": analysis.get("public_emails", []),
        "public_phones": analysis.get("public_phones", []),
        "social_links": analysis.get("social_links", []),
    }
