"""Score arithmetic, bands, missing/uncertain evidence handling."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.scoring import WEIGHTS, band_for, compute_score, recommend_services


def test_weights_sum_to_100():
    assert sum(WEIGHTS.values()) == 100


def test_all_strong_scores_100():
    signals = {
        "website_quality": "none",  # max digital need
        "commercial_fit": "strong",
        "last_activity_days": 5,
        "service_fit": "strong",
        "buying_signal": True,
        "public_email": "x@biz.com",
        "public_phone": "+2348012345678",
        "has_official_profile": True,
        "evidence_count": 3,
        "verified_field_count": 3,
    }
    score, band, factors = compute_score(signals)
    assert score == 100
    assert band == "hot"
    assert sum(f.points for f in factors) == 100


def test_all_unknown_is_low_but_not_zero():
    score, band, factors = compute_score({})
    assert 0 < score < 40
    assert band in ("very_low", "low", "medium")
    # every factor present and within its max
    names = {f.factor for f in factors}
    assert names == set(WEIGHTS)
    for f in factors:
        assert 0 <= f.points <= f.weight_max == WEIGHTS[f.factor]


def test_missing_evidence_scored_conservatively():
    score_none, _, _ = compute_score({})
    score_some, _, _ = compute_score({"evidence_count": 5, "verified_field_count": 5})
    assert score_some > score_none


def test_bands():
    assert band_for(85) == "hot"
    assert band_for(60) == "high"
    assert band_for(45) == "medium"
    assert band_for(25) == "low"
    assert band_for(5) == "very_low"


def test_never_exceeds_100():
    signals = {
        "website_quality": "none", "commercial_fit": "strong", "last_activity_days": 1,
        "service_fit": "strong", "buying_signal": True, "public_email": "a@b.co",
        "public_phone": "+1", "has_official_profile": True,
        "evidence_count": 99, "verified_field_count": 99,
    }
    score, _, _ = compute_score(signals)
    assert score <= 100


def test_recommend_services():
    recs = recommend_services({"website_quality": "none", "buying_signal": True})
    assert any("website" in r.lower() for r in recs)
    assert any("request" in r.lower() for r in recs)
