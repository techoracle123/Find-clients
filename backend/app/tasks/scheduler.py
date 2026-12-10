"""Low-footprint local scheduler. Disabled by default; cycles are status-based/idempotent."""
import logging
import threading
import time

log = logging.getLogger(__name__)
_started = False


def _loop():
    while True:
        time.sleep(300)
        db = None
        try:
            from app.database import SessionLocal
            from app.services import settings_service
            db = SessionLocal()
            if settings_service.get_setting(db, "automation_enabled") != "true":
                continue
            if settings_service.get_setting(db, "emergency_stop") == "true":
                continue
            from app.services.operations import execute_cycle
            result = execute_cycle(db, limit=5)
            log.info("Scheduled operations cycle: %s", result)
        except Exception:
            log.exception("Scheduler cycle failed")
        finally:
            if db is not None:
                db.close()


def start_scheduler():
    global _started
    if _started:
        return
    _started = True
    threading.Thread(target=_loop, daemon=True, name="clienthunter-scheduler").start()
    log.info("Background scheduler started (5-minute cycle; disabled until configured).")
