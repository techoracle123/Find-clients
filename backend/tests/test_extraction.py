"""HTML/JSON-LD/contact extraction — never guesses contacts."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.extraction import (content_hash, extract_from_html, extract_from_text,
                            looks_like_job_posting, normalize_domain, normalize_name)

HTML = """
<html><head>
<title>Acme Foods Ltd | Fresh catering in Lagos</title>
<meta name="description" content="Acme Foods provides catering in Lagos.">
<meta name="viewport" content="width=device-width">
<script type="application/ld+json">
{"@type": "LocalBusiness", "name": "Acme Foods Ltd", "description": "Catering service",
 "address": {"addressLocality": "Lagos", "addressCountry": "NG"}}
</script>
</head><body>
<p>Contact us at <a href="mailto:hello@acmefoods.example">hello@acmefoods.example</a></p>
<p>Call: <a href="tel:+2348012345678">+234 801 234 5678</a></p>
<a href="https://facebook.com/acmefoods">Facebook</a>
</body></html>
"""

JOB_HTML = "<html><body><h1>Job Vacancy: Web Developer</h1><p>We are hiring. Job description: code stuff. Apply now for this job.</p></body></html>"


def test_extract_name_from_jsonld():
    ext = extract_from_html(HTML, "https://acmefoods.example")
    assert ext.business_name == "Acme Foods Ltd"
    assert ext.description == "Catering service"
    assert "Lagos" in ext.location


def test_extract_email_and_phone_observed_only():
    ext = extract_from_html(HTML, "https://acmefoods.example")
    assert ext.public_email == "hello@acmefoods.example"
    assert ext.public_phone == "+2348012345678"


def test_no_email_when_none_present():
    ext = extract_from_html("<html><body><p>Nothing here</p></body></html>", "https://x.example")
    assert ext.public_email == ""
    assert ext.public_phone == ""


def test_job_posting_excluded():
    assert looks_like_job_posting("Job vacancy: Driver needed. Job description follows.") is True
    ext = extract_from_html(JOB_HTML, "https://jobs.example/1")
    assert ext.is_job_posting is True


def test_profiles_detected():
    ext = extract_from_html(HTML, "https://acmefoods.example")
    assert "facebook.com" in ext.official_profiles


def test_normalize():
    assert normalize_name("Acme Foods Ltd.") == "acme foods"
    assert normalize_domain("https://www.Acme-Foods.Example/path") == "acme-foods.example"


def test_content_hash_stable():
    assert content_hash("abc") == content_hash("abc")
    assert content_hash("abc") != content_hash("abd")


def test_extract_from_text():
    ext = extract_from_text("Big Ventures\nWe sell things\nMail: info@bigventures.example", "https://bigventures.example")
    assert ext.business_name == "Big Ventures"
    assert ext.public_email == "info@bigventures.example"
