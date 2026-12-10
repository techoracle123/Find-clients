"""Ollama client — one lightweight model serves all agent roles (8GB RAM friendly)."""
import json
import logging
import httpx

log = logging.getLogger(__name__)


class OllamaClient:
    def __init__(self, base_url: str, model: str, timeout: float = 60.0):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def available(self) -> dict:
        try:
            r = httpx.get(f"{self.base_url}/api/tags", timeout=5)
            if r.status_code == 200:
                models = [m.get("name", "") for m in r.json().get("models", [])]
                return {"available": True, "models": models,
                        "model_present": any(self.model in m for m in models)}
            return {"available": False, "models": [], "model_present": False, "error": f"HTTP {r.status_code}"}
        except Exception as e:
            return {"available": False, "models": [], "model_present": False, "error": str(e)[:200]}

    def chat(self, system: str, user: str, json_mode: bool = False) -> str | None:
        try:
            payload = {"model": self.model,
                       "messages": [{"role": "system", "content": system},
                                    {"role": "user", "content": user}],
                       "stream": False}
            if json_mode:
                payload["format"] = "json"
            r = httpx.post(f"{self.base_url}/api/chat", json=payload, timeout=self.timeout)
            if r.status_code == 200:
                return r.json().get("message", {}).get("content", "")
            log.warning("Ollama returned HTTP %s", r.status_code)
            return None
        except Exception as e:
            log.warning("Ollama chat failed: %s", e)
            return None
