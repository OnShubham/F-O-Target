import logging
import smtplib
import time
from pathlib import Path
from zipfile import BadZipFile

from openpyxl.utils.exceptions import InvalidFileException

from app.core.config import Settings
from app.services.alert_store import (
    claim_due_alert,
    get_meta,
    initialize_database,
    mark_delivery_failure,
    mark_sent,
    record_snapshot,
    set_monitor_error,
    update_heartbeat,
)
from app.services.mailer import send_alert_email
from app.services.source_reader import google_snapshot_signature, read_source_ranges
from app.services.workbook_reader import read_ranges


logger = logging.getLogger(__name__)


def process_workbook(settings: Settings) -> int:
    workbook_path: Path = settings.workbook_path
    before = workbook_path.stat()
    if time.time() - before.st_mtime < 2:
        return 0

    signature = (
        f"{before.st_mtime_ns}:{before.st_size}:{settings.tolerance_percent:g}"
    )
    if get_meta(settings.database_path, "last_signature") == signature:
        return 0

    snapshot = read_ranges(settings.tolerance_percent, workbook_path)
    if snapshot["valid"] == 0:
        raise ValueError("Workbook contains no usable range rows")
    after = workbook_path.stat()
    if (before.st_mtime_ns, before.st_size) != (after.st_mtime_ns, after.st_size):
        logger.info("Workbook changed during reading; retrying on the next cycle")
        return 0

    queued = record_snapshot(settings.database_path, snapshot, signature)
    logger.info(
        "Processed workbook: %s scripts, %s current hits, %s new alerts",
        snapshot["total"], snapshot["hits"], queued,
    )
    return queued


def process_google_sheet(settings: Settings) -> int:
    snapshot = read_source_ranges(settings, settings.tolerance_percent)
    if snapshot["valid"] == 0:
        raise ValueError("Google Sheet contains no usable range rows")
    signature = google_snapshot_signature(settings, snapshot)
    if get_meta(settings.database_path, "last_signature") == signature:
        return 0

    queued = record_snapshot(settings.database_path, snapshot, signature)
    logger.info(
        "Processed Google Sheet: %s scripts, %s current hits, %s new alerts",
        snapshot["total"], snapshot["hits"], queued,
    )
    return queued


def deliver_pending(settings: Settings) -> int:
    if not settings.smtp_ready:
        return 0

    sent = 0
    for _ in range(50):
        alert = claim_due_alert(settings.database_path)
        if alert is None:
            break
        try:
            send_alert_email(alert, settings)
        except smtplib.SMTPAuthenticationError:
            mark_delivery_failure(
                settings.database_path, alert["id"], alert["attempts"],
                "SMTP authentication failed", False,
            )
            logger.error("SMTP authentication failed; check .env credentials")
            break
        except (smtplib.SMTPRecipientsRefused, smtplib.SMTPNotSupportedError):
            mark_delivery_failure(
                settings.database_path, alert["id"], alert["attempts"],
                "SMTP server rejected the recipient or TLS method", False,
            )
            logger.error("SMTP rejected alert %s", alert["id"])
            break
        except (smtplib.SMTPException, OSError) as exc:
            mark_delivery_failure(
                settings.database_path, alert["id"], alert["attempts"],
                f"Temporary SMTP error ({type(exc).__name__})", True,
            )
            logger.warning("Temporary SMTP error for alert %s: %s", alert["id"], exc)
            break
        except Exception as exc:
            mark_delivery_failure(
                settings.database_path, alert["id"], alert["attempts"],
                f"Could not build alert email ({type(exc).__name__})", False,
            )
            logger.exception("Could not build alert email %s", alert["id"])
            break
        else:
            mark_sent(settings.database_path, alert["id"])
            logger.info("Sent alert %s for %s", alert["id"], alert["script"])
            sent += 1
    return sent


def run_cycle(settings: Settings) -> None:
    initialize_database(settings.database_path)
    update_heartbeat(settings.database_path)
    try:
        if settings.data_source == "google_sheets":
            process_google_sheet(settings)
        else:
            process_workbook(settings)
    except FileNotFoundError:
        set_monitor_error(settings.database_path, "Data source file was not found")
        logger.error("Data source file not found: %s", settings.workbook_path)
    except (OSError, ValueError, KeyError, BadZipFile, InvalidFileException) as exc:
        set_monitor_error(
            settings.database_path, f"Data source check failed: {exc}"
        )
        logger.exception("Data source check failed")
    deliver_pending(settings)
