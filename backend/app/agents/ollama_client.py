"""Ollama client. The app must remain fully usable when Ollama is absent:
every agent has a deterministic rule-based fallback."""
import logging
import httpx
from app.config import settings

logger = logging.getLogger("clienthunter.ollama")


def health() -> dict:
    try:
        with httpx.Client(timeout=5) as client:
            resp = client.get(f"{settings.ollama_url}/api/tags")
            resp.raise_for_status()
            models = [m.get("name", "") for m in resp.json().get("models", [])]
        return {"available": True, "models": models,
                "model_available": settings.ollama_model in models or any(
                    m.startswith(settings.ollama_model.split(":")[0]) for m in models)}
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "models": [], "model_available": False, "error": str(exc)}


def generate(system: str, user: str) -> str | None:
    """Return model text or None if Ollama is unavailable."""
    try:
        with httpx.Client(timeout=settings.ollama_timeout) as client:
            resp = client.post(
                f"{settings.ollama_url}/api/generate",
                json={"model": settings.ollama_model, "system": system, "prompt": user, "stream": False},
            )
            resp.raise_for_status()
            return resp.json().get("response", "")
    except Exception as exc:  # noqa: BLE001
        logger.info("Ollama unavailable, using rule-based fallback: %s", exc)
        return None
