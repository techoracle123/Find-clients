from app.research.website import analyse_website
from app.agents.scorer import priority_for


def test_analyse_invalid_url():
    r = analyse_website("not a url at all ::")
    assert r["ok"] is False
    assert r["error"]


def test_priority_bands():
    assert priority_for(90) == "high"
    assert priority_for(70) == "medium"
    assert priority_for(50) == "low"
    assert priority_for(10) == "deprioritise"
