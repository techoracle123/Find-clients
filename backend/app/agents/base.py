import logging
import time
from sqlalchemy.orm import Session
from app.models import AgentExecution, Prospect

logger = logging.getLogger("clienthunter.agents")


class Agent:
    name = "base"
    system_prompt = ""

    def run(self, db: Session, prospect: Prospect, **kwargs) -> dict:
        start = time.time()
        status, output, error = "completed", "", ""
        try:
            result = self.execute(db, prospect, **kwargs)
            output = result.get("summary", "")
            status = result.get("status", "completed")
            result["agent"] = self.name
            return result
        except Exception as exc:  # noqa: BLE001
            logger.exception("Agent %s failed", self.name)
            status, error = "failed", str(exc)
            return {"status": "failed", "summary": f"{self.name} failed: {exc}", "error": error}
        finally:
            db.add(AgentExecution(
                agent_name=self.name,
                prospect_id=prospect.id if prospect else None,
                status=status,
                input_summary=f"Prospect: {prospect.business_name if prospect else '—'}",
                output_summary=output[:2000],
                error=error,
                duration_ms=round((time.time() - start) * 1000, 1),
            ))
            db.commit()

    def execute(self, db: Session, prospect: Prospect) -> dict:  # pragma: no cover
        raise NotImplementedError
