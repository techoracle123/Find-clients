"""Base agent: logging, execution history, Ollama-with-fallback pattern."""
import json
import logging
import time
from sqlalchemy.orm import Session
from app.agents.llm import OllamaClient
from app.models import AgentExecution
from app.services import settings_service

log = logging.getLogger(__name__)


class BaseAgent:
    name = "base"
    system_prompt = "You are a helpful business development assistant. Be accurate and never invent facts."

    def __init__(self, db: Session):
        self.db = db
        self.ollama = OllamaClient(
            settings_service.get_setting(db, "ollama_url"),
            settings_service.get_setting(db, "ollama_model"),
        )

    def log_execution(self, prospect_id, status, input_summary, output_summary, error="", duration_ms=0):
        self.db.add(AgentExecution(
            agent_name=self.name, prospect_id=prospect_id, status=status,
            input_summary=input_summary[:1000], output_summary=output_summary[:2000],
            error=error[:1000], duration_ms=duration_ms,
        ))
        self.db.commit()
        log.info("Agent %s -> %s", self.name, status)

    def run(self, prospect_id, input_summary, fallback_fn):
        """Run fallback (deterministic) logic; optionally enhance with Ollama. Always logs."""
        start = time.time()
        try:
            result = fallback_fn()
            duration = int((time.time() - start) * 1000)
            self.log_execution(prospect_id, "success", input_summary, str(result)[:500], "", duration)
            return result
        except Exception as e:
            duration = int((time.time() - start) * 1000)
            self.log_execution(prospect_id, "failed", input_summary, "", str(e), duration)
            raise

    def ai_enhance(self, user_prompt: str) -> str | None:
        """Optional Ollama enhancement. Returns None when Ollama unavailable (fallback used)."""
        health = self.ollama.available()
        if not health.get("available") or not health.get("model_present"):
            return None
        return self.ollama.chat(self.system_prompt, user_prompt)

    def ai_json(self, user_prompt: str) -> dict | None:
        """Request a structured local-model result; invalid output uses deterministic fallback."""
        health = self.ollama.available()
        if not health.get("available") or not health.get("model_present"):
            return None
        raw = self.ollama.chat(self.system_prompt, user_prompt, json_mode=True)
        if not raw:
            return None
        try:
            value = json.loads(raw)
            return value if isinstance(value, dict) else None
        except (json.JSONDecodeError, TypeError):
            log.warning("Agent %s returned invalid JSON; using deterministic fallback", self.name)
            return None
