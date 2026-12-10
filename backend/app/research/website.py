"""Evidence-based website research. Fetches a public homepage and extracts
only directly observable facts. Never invents findings."""
import logging
import re
import time
from html.parser import HTMLParser
from urllib.parse import urlparse

import httpx

from app.config import settings

logger = logging.getLogger("clienthunter.research")


class _Parser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""
        self._in_title = False
        self.meta = {}
        self.links = []
        self.forms = 0
        self.images_without_alt = 0
        self.images = 0
        self.text_parts = []
        self._skip = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self._in_title = True
        elif tag == "meta":
            key = a.get("name") or a.get("property") or ""
            if key:
                self.meta[key.lower()] = a.get("content", "")
        elif tag == "a" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "form":
            self.forms += 1
        elif tag == "img":
            self.images += 1
            if not a.get("alt"):
                self.images_without_alt += 1
        elif tag in ("script", "style"):
            self._skip = True

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag in ("script", "style"):
            self._skip = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data.strip()
        if not self._skip and data.strip():
            self.text_parts.append(data.strip())


def analyse_website(url: str) -> dict:
    """Return {'ok': bool, 'evidence': [...], 'facts': {...}, 'error': str}."""
    if not url:
        return {"ok": False, "evidence": [], "facts": {}, "error": "No website URL supplied."}
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    parsed = urlparse(url)
    if not parsed.netloc:
        return {"ok": False, "evidence": [], "facts": {}, "error": f"Invalid URL: {url}"}

    evidence = []
    facts = {"url": url, "host": parsed.netloc}

    def add(category, finding, evidence_text, confidence, impact, recommendation):
        evidence.append({
            "category": category, "finding": finding, "evidence_text": evidence_text,
            "source_url": url, "confidence": confidence, "impact": impact,
            "recommendation": recommendation,
        })

    try:
        with httpx.Client(timeout=settings.research_timeout, follow_redirects=True,
                         headers={"User-Agent": "CLIENTHUNTER-AI research/1.0 (local business research)"}) as client:
            resp = client.get(url)
        facts["status_code"] = resp.status_code
        facts["final_url"] = str(resp.url)
        facts["content_length"] = len(resp.text)
        if resp.status_code >= 400:
            add("website_status", f"Website returned HTTP {resp.status_code}.",
                f"GET {url} -> {resp.status_code}", "verified",
                "Prospects cannot reach the business online.",
                "Investigate whether the site is down or moved; a rebuild may be the opportunity.")
            return {"ok": False, "evidence": evidence, "facts": facts,
                    "error": f"Website returned HTTP {resp.status_code}."}
    except httpx.TimeoutException:
        add("website_status", "Website timed out during research.",
            f"GET {url} timed out after {settings.research_timeout}s", "verified",
            "Site may be slow or unreachable.", "Retry later; note as possible performance issue.")
        return {"ok": False, "evidence": evidence, "facts": facts, "error": "Website request timed out."}
    except httpx.InvalidURL as exc:
        return {"ok": False, "evidence": evidence, "facts": facts, "error": f"Invalid URL: {exc}"}
    except httpx.RequestError as exc:
        add("website_status", f"Website could not be reached ({exc.__class__.__name__}).",
            f"GET {url} failed: {exc}", "verified",
            "Business may have no working website.", "Verify via directory listing or social profile.")
        return {"ok": False, "evidence": evidence, "facts": facts,
                "error": f"Website unreachable: {exc.__class__.__name__}."}

    html = resp.text
    p = _Parser()
    try:
        p.feed(html)
    except Exception as exc:  # noqa: BLE001
        logger.warning("HTML parse error for %s: %s", url, exc)

    facts["title"] = p.title
    facts["meta_description"] = p.meta.get("description", "")
    facts["has_viewport"] = "viewport" in p.meta
    facts["has_og_tags"] = any(k.startswith("og:") for k in p.meta)
    facts["form_count"] = p.forms
    facts["link_count"] = len(p.links)
    facts["image_count"] = p.images
    facts["images_without_alt"] = p.images_without_alt
    facts["word_count"] = len(" ".join(p.text_parts).split())
    facts["is_https"] = url.startswith("https://")
    facts["has_mailto"] = any(h.startswith("mailto:") for h in p.links)
    facts["has_tel"] = any(h.startswith("tel:") for h in p.links)
    social = [h for h in p.links if any(s in h for s in ("facebook.com", "instagram.com", "linkedin.com", "twitter.com", "x.com", "wa.me", "whatsapp"))]
    facts["social_links"] = social[:5]
    facts["has_booking_keywords"] = bool(re.search(r"book|reserve|appointment|admission|apply|enquire|enquiry|contact", " ".join(p.text_parts).lower()))
    facts["has_ecommerce"] = bool(re.search(r"add to cart|checkout|shop|buy now|price", " ".join(p.text_parts).lower()))

    add("website_status", "Website is reachable.", f"HTTP {resp.status_code} at {resp.url}", "verified",
        "Business has an online presence to improve.", "Assess quality gaps below.")
    if p.title:
        add("identity", f"Page title: '{p.title}'.", p.title, "verified",
            "Title helps identify the business and its positioning.", "Use to personalise outreach.")
    else:
        add("identity", "No page title found.", "No <title> element parsed", "verified",
            "Weakens search visibility and professionalism.", "Recommend SEO-friendly rebuild.")
    if facts["is_https"]:
        add("security", "Site uses HTTPS.", url, "verified", "Basic trust/security present.", "No action needed.")
    else:
        add("security", "Site does not use HTTPS (or redirects insecurely).", url, "verified",
            "Browsers may warn visitors; trust is reduced.", "Recommend HTTPS migration.")
    if facts["has_viewport"]:
        add("mobile", "Mobile viewport meta tag present.", "viewport meta found", "verified",
            "Site declares mobile responsiveness.", "Verify rendering on a real device before claiming issues.")
    else:
        add("mobile", "No mobile viewport meta tag found.", "No viewport meta parsed", "verified",
            "Site may render poorly on phones, where most customers browse.",
            "Recommend a mobile-first rebuild.")
    if p.forms == 0:
        add("enquiry_process", "No enquiry/contact form detected on homepage.",
            f"forms found: 0, links: {len(p.links)}", "verified",
            "Visitors may have no structured way to enquire.", "Recommend enquiry/booking form with notifications.")
    else:
        add("enquiry_process", f"{p.forms} form(s) detected on homepage.",
            f"forms found: {p.forms}", "verified", "Enquiry channel exists.", "Check form usability manually.")
    if not facts["has_mailto"] and not facts["has_tel"]:
        add("contact_access", "No mailto: or tel: links detected on homepage.",
            f"mailto={facts['has_mailto']} tel={facts['has_tel']}", "verified",
            "Contact details may be hard to find.", "Recommend prominent contact block / click-to-call.")
    if facts["meta_description"]:
        add("seo", "Meta description present.", p.meta.get("description", "")[:120], "verified",
            "Search snippet can be controlled.", "No action needed.")
    else:
        add("seo", "No meta description found.", "meta description absent", "verified",
            "Search results may show unhelpful snippets.", "Recommend SEO metadata as part of rebuild.")
    if p.images and p.images_without_alt / max(p.images, 1) > 0.5:
        add("accessibility", f"{p.images_without_alt}/{p.images} images lack alt text.",
            f"images={p.images} without_alt={p.images_without_alt}", "verified",
            "Accessibility and SEO are weakened.", "Recommend accessible rebuild.")
    if facts["word_count"] < 80:
        add("content", f"Homepage appears thin ({facts['word_count']} words).",
            f"word_count={facts['word_count']}", "verified",
            "Thin content may not explain services or build trust.", "Recommend richer service content.")
    if social:
        add("social_presence", f"Social links detected: {len(social)}.", ", ".join(social[:3]), "verified",
            "Business is active on social channels.", "Cross-promote a website rebuild.")
    else:
        add("social_presence", "No social links detected on homepage.",
            "no social hrefs parsed", "verified",
            "Social proof may be disconnected from the website.", "Recommend social integration.")
    if facts["has_booking_keywords"]:
        add("booking_process", "Booking/enquiry keywords detected on homepage.",
            "keyword scan matched", "verified", "Some self-service journey may exist.", "Test the journey manually.")
    else:
        add("booking_process", "No booking/reservation/admissions keywords detected.",
            "keyword scan found none", "inferred",
            "Booking may be handled manually (phone/WhatsApp).",
            "Recommend online booking/reservation system — confirm with owner.")
    return {"ok": True, "evidence": evidence, "facts": facts, "error": ""}
