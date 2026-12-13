"""Background worker entrypoint (PostgreSQL jobs queue)."""

import logging
import time

from app.core.config import get_settings
from app.core.logging import configure_logging

logger = logging.getLogger("motion.worker")


def run_worker_loop(poll_interval_seconds: int = 5) -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    logger.info("MOTION background worker initialized (Phase 1 stub)")
    while True:
        time.sleep(poll_interval_seconds)


if __name__ == "__main__":
    run_worker_loop()
