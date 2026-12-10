"""Optional local Ollama analysis. Non-blocking for core research:
if Ollama is missing/fails, research continues and queued/failed analyses are surfaced."""
import hashlib
import json
from typing import Any, Optional

from .config import settings
from .db import db_conn, now_iso
from .http_client import make_client

REQUIRED_FIELDS = ("digital_need_summary", "recommended_services", "outreach_angle", "risk_notes")


def model_available() -> tuple[bool, str]:
    if not settings.ollama_enabled:
        return False, "Ollama analysis disabled (OLLAMA_ENABLED=false)."
    try:
        with make_client(5) as client:
            resp = client.get(f"{settings.ollama_base_url}/api/tags")
        if resp.status_code != 200:
            return False, f"Ollama API returned HTTP {resp.status_code}"
        models = [m.get("name", "") for m in resp.json().get("models", [])]
        if settings.ollama_model not in models and not any(m.startswith(settings.ollama_model.split(":")[0]) for m in models):
            return False, f"Model '{settings.ollama_model}' not installed. Installed: {models or 'none'}"
        return True, f"Ollama ready with {settings.ollama_model}"
    except Exception as e:  # noqa: BLE001
        return False, f"Ollama unreachable: {str(e)[:120]}"


def validate_output(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("Model output is not a JSON object")
    out: dict[str, Any] = {}
    for f in REQUIRED_FIELDS:
        v = data.get(f)
        if f == "recommended_services":
            out[f] = [str(s) for s in v][:5] if isinstance(v, list) else []
        elif f in ("risk_notes",):
            out[f] = [str(s) for s in v][:5] if isinstance(v, list) else ([str(v)] if v else [])
        else:
            out[f] = str(v) if v is not None else ""
    if not out["digital_need_summary"] and not out["recommended_services"]:
        raise ValueError("Model output missing required content")
    return out


def analyze(prospect_row: dict[str, Any]) -> dict[str, Any]:
    """One-model-at-a-time, bounded: single request with timeout and one retry."""
    ok, msg = model_available()
    pid = int(prospect_row["id"])
    input_blob = json.dumps({k: prospect_row[k] for k in ("business_name", "description", "industry", "location", "official_site") if k in prospect_row}, sort_keys=True)
    input_hash = hashlib.sha256(input_blob.encode()).hexdigest()[:32]
    with db_conn() as conn:
        cur = conn.execute(
            "INSERT INTO ai_analyses(prospect_id,model,status,input_hash,output,created_at) VALUES(?,?,?,?,?,?)",
            (pid, settings.ollama_model, "queued" if ok else "failed", input_hash, "{}", now_iso()),
        )
        analysis_id = cur.lastrowid
    if not ok:
        with db_conn() as conn:
            conn.execute("UPDATE ai_analyses SET status='failed', error=? WHERE id=?", (msg, analysis_id))
        return {"analysis_id": analysis_id, "status": "failed", "error": msg}

    prompt = (
        "You are a business analyst for a digital-services agency. Analyse this business and "
        "respond ONLY with JSON containing: digital_need_summary (string), recommended_services (array of strings), "
        "outreach_angle (string), risk_notes (array of strings). Base everything on the provided facts only; "
        "do not invent details.\n\nFACTS:\n" + input_blob
    )
    last_err = ""
    for attempt in range(2):
        try:
            with make_client(settings.ollama_timeout) as client:
                resp = client.post(
                    f"{settings.ollama_base_url}/api/generate",
                    json={"model": settings.ollama_model, "prompt": prompt, "stream": False,
                          "format": "json", "options": {"num_ctx": 2048}},
                )
            if resp.status_code != 200:
                last_err = f"HTTP {resp.status_code}"
                continue
            raw = resp.json().get("response", "{}")
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                last_err = "Model returned invalid JSON"
                continue
            validated = validate_output(parsed)
            with db_conn() as conn:
                conn.execute("UPDATE ai_analyses SET status='completed', output=?, error='' WHERE id=?",
                             (json.dumps(validated), analysis_id))
            return {"analysis_id": analysis_id, "status": "completed", "output": validated}
        except Exception as e:  # noqa: BLE001
            last_err = str(e)[:200]
    with db_conn() as conn:
        conn.execute("UPDATE ai_analyses SET status='failed', error=? WHERE id=?", (last_err, analysis_id))
    return {"analysis_id": analysis_id, "status": "failed", "error": last_err}


def queue_state() -> dict[str, Any]:
    with db_conn() as conn:
        counts = {r["status"]: r["c"] for r in conn.execute("SELECT status, COUNT(*) c FROM ai_analyses GROUP BY status")}
    ok, msg = model_available()
    return {"enabled": settings.ollama_enabled, "model": settings.ollama_model,
            "available": ok, "availability_message": msg, "counts": counts}
