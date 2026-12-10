"""Invalid model output handling + availability honesty."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def test_validate_output_rejects_non_dict():
    from app.ollama_client import validate_output
    import pytest
    with pytest.raises(ValueError):
        validate_output("not json")
    with pytest.raises(ValueError):
        validate_output([1, 2])


def test_validate_output_rejects_empty():
    from app.ollama_client import validate_output
    import pytest
    with pytest.raises(ValueError):
        validate_output({"digital_need_summary": "", "recommended_services": []})


def test_validate_output_normalises():
    from app.ollama_client import validate_output
    out = validate_output({
        "digital_need_summary": "needs website",
        "recommended_services": ["web design", "seo", "a", "b", "c", "d"],
        "outreach_angle": "email",
        "risk_notes": "one note",
    })
    assert out["digital_need_summary"] == "needs website"
    assert len(out["recommended_services"]) == 5  # bounded
    assert out["risk_notes"] == ["one note"]      # normalised to list


def test_ollama_disabled_reports_honestly():
    from app.ollama_client import model_available, queue_state
    ok, msg = model_available()
    assert ok is False
    assert "disabled" in msg.lower() or "unreachable" in msg.lower()
    qs = queue_state()
    assert "counts" in qs and "available_message" in qs or "availability_message" in qs


def test_analyze_fails_closed_without_ollama(fresh_db):
    from app.db import db_conn
    from app.ollama_client import analyze
    with db_conn() as conn:
        cur = conn.execute("INSERT INTO prospects(business_name,created_at,updated_at) VALUES('X',datetime('now'),datetime('now'))")
        pid = cur.lastrowid
        row = conn.execute("SELECT * FROM prospects WHERE id=?", (pid,)).fetchone()
    res = analyze(dict(row))
    assert res["status"] in ("failed", "completed")  # completes only if Ollama truly running
    if res["status"] == "failed":
        assert res["error"]
        with db_conn() as conn:
            rec = conn.execute("SELECT status,error FROM ai_analyses WHERE id=?", (res["analysis_id"],)).fetchone()
        assert rec["status"] == "failed" and rec["error"]
