import logging
import time

from app.core.config import get_settings
from app.services.monitor import run_cycle


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    settings = get_settings()
    logging.info(
        "Starting monitor: workbook=%s, tolerance=%s%%, interval=%ss, smtp=%s",
        settings.workbook_path,
        settings.tolerance_percent,
        settings.poll_seconds,
        "configured" if settings.smtp_ready else "waiting for .env settings",
    )
    try:
        while True:
            try:
                run_cycle(settings)
            except Exception:
                logging.exception("Monitor cycle failed; it will retry")
            time.sleep(settings.poll_seconds)
    except KeyboardInterrupt:
        logging.info("Monitor stopped")


if __name__ == "__main__":
    main()
