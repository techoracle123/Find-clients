"""Public-evidence extraction: HTML, JSON-LD, meta, contacts. Never guesses contacts."""
import hashlib
import json
import re
import warnings
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d[\d\s\-().]{7,}\d)")
FREE_MAIL = {"gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "proton.me", "protonmail.com"}
JOB_KEYWORDS = ("job vacancy", "we are hiring", "vacancy:", "apply now for this job", "job description", "responsibilities")
SOCIAL_HOSTS = ("facebook.com", "instagram.com", "linkedin.com", "twitter.com", "x.com", "tiktok.com", "youtube.com", "wa.me")


@dataclass
class ExtractedBusiness:
    business_name: str = ""
    description: str = ""
    industry: str = ""
    location: str = ""
    official_site: str = ""
    public_email: str = ""
    public_phone: str = ""
    official_profiles: dict[str, str] = field(default_factory=dict)
    json_ld: list[dict[str, Any]] = field(default_factory=list)
    raw_text: str = ""
    is_job_posting: bool = False
    confidence_notes: list[str] = field(default_factory=list)


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()[:32]


def normalize_name(name: str) -> str:
    n = re.sub(r"[^a-z0-9 ]", " ", (name or "").lower())
    n = re.sub(r"\s+", " ", n).strip()
    for suffix in (" ltd", " limited", " inc", " llc", " plc", " company", " co"):
        if n.endswith(suffix):
            n = n[: -len(suffix)].strip()
    return n


def normalize_domain(url: str) -> str:
    try:
        host = urlparse(url or "").hostname or ""
        return host.lower().removeprefix("www.")
    except Exception:
        return ""


def looks_like_job_posting(text: str) -> bool:
    low = (text or "").lower()
    hits = sum(1 for k in JOB_KEYWORDS if k in low)
    return hits >= 2


def extract_from_html(html: str, page_url: str) -> ExtractedBusiness:
    out = ExtractedBusiness(official_site=page_url)
    if not html:
        return out
    soup = BeautifulSoup(html, "html.parser")
    out.raw_text = soup.get_text(separator=" ", strip=True)[:20000]

    # JSON-LD
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            data = json.loads(script.string or "")
            items = data if isinstance(data, list) else [data]
            for it in items:
                if isinstance(it, dict):
                    out.json_ld.append(it)
        except Exception:
            continue

    def ld_get(key: str) -> str:
        for item in out.json_ld:
            if isinstance(item, dict) and item.get(key):
                v = item[key]
                return str(v) if not isinstance(v, (dict, list)) else ""
        return ""

    out.business_name = ld_get("name") or ""
    if not out.business_name:
        og = soup.find("meta", attrs={"property": "og:site_name"})
        if og and og.get("content"):
            out.business_name = str(og["content"]).strip()
    if not out.business_name:
        title = soup.title.string.strip() if soup.title and soup.title.string else ""
        # strip common suffixes
        out.business_name = re.split(r"\s*[\|\-–—]\s*", title)[0].strip()[:200]
    out.description = ld_get("description") or ""
    if not out.description:
        meta = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", attrs={"property": "og:description"})
        if meta and meta.get("content"):
            out.description = str(meta["content"]).strip()[:2000]
    # JSON-LD address can be a dict or a string
    for item in out.json_ld:
        if not isinstance(item, dict):
            continue
        addr = item.get("address")
        if isinstance(addr, dict):
            out.location = ", ".join(str(addr.get(k, "")) for k in ("addressLocality", "addressRegion", "addressCountry") if addr.get(k))
            break
        if isinstance(addr, str) and addr.strip():
            out.location = addr.strip()
            break
    if not out.location:
        geo = soup.find("meta", attrs={"name": "geo.region"})
        if geo and geo.get("content"):
            out.location = str(geo["content"]).strip()

    # Emails: mailto links + visible text. Only observed, never guessed.
    emails: list[str] = []
    for a in soup.find_all("a", href=True):
        href = str(a["href"])
        if href.lower().startswith("mailto:"):
            m = EMAIL_RE.search(href)
            if m:
                emails.append(m.group(0).lower())
    for m in EMAIL_RE.finditer(out.raw_text):
        emails.append(m.group(0).lower())
    # Prefer business-domain email over free-mail
    biz = [e for e in emails if e.split("@")[-1] not in FREE_MAIL]
    out.public_email = (biz[0] if biz else (emails[0] if emails else ""))
    if emails and not biz:
        out.confidence_notes.append("Only free-mail address observed; treat as unverified.")

    # Phones: tel: links preferred
    phones: list[str] = []
    for a in soup.find_all("a", href=True):
        href = str(a["href"])
        if href.lower().startswith("tel:"):
            phones.append(href[4:].strip())
    if not phones:
        # conservative: only if + or long digit runs near contact words — skip noisy text scan
        pass
    out.public_phone = phones[0] if phones else ""

    # Official profiles
    for a in soup.find_all("a", href=True):
        href = str(a["href"])
        for host in SOCIAL_HOSTS:
            if host in href and host not in out.official_profiles:
                out.official_profiles[host] = href

    out.is_job_posting = looks_like_job_posting(out.raw_text)
    return out


def extract_from_text(text: str, source_url: str = "") -> ExtractedBusiness:
    out = ExtractedBusiness(official_site=source_url)
    out.raw_text = (text or "")[:20000]
    first_line = (text or "").strip().splitlines()[0] if (text or "").strip() else ""
    out.business_name = first_line[:200]
    out.description = (text or "").strip()[:2000]
    m = EMAIL_RE.search(text or "")
    if m:
        out.public_email = m.group(0).lower()
    out.is_job_posting = looks_like_job_posting(text or "")
    return out
