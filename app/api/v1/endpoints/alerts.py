import smtplib
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request

from app.core.config import get_settings
from app.services.alert_store import (
    list_alerts,
    monitor_status,
    retry_failed_alerts,
)
from app.services.mailer import MailConfigurationError, send_test_email


router = APIRouter(prefix="/alerts")


def _require_local(request: Request) -> None:
    if request.client is None or request.client.host not in {"127.0.0.1", "::1"}:
        raise HTTPException(status_code=403, detail="This action is available on localhost only.")
    if request.headers.get("X-FNO-Action") != "dashboard":
        raise HTTPException(status_code=403, detail="This action requires the dashboard.")


@router.get("")
def alert_history() -> dict:
    settings = get_settings()
    return {"alerts": list_alerts(settings.database_path)}


@router.get("/status")
def alert_status() -> dict:
    settings = get_settings()
    status = monitor_status(settings.database_path)
    heartbeat = status["last_heartbeat_at"]
    online = False
    if heartbeat:
        age = datetime.now(timezone.utc) - datetime.fromisoformat(heartbeat)
        online = age.total_seconds() <= settings.poll_seconds * 2 + 10
    return {
        **status,
        "monitor_online": online,
        "smtp_configured": settings.smtp_ready,
        "email_tolerance_percent": settings.tolerance_percent,
        "poll_seconds": settings.poll_seconds,
        "data_source": settings.data_source,
        "google_access_ready": (
            bool(settings.google_sheet_id)
            and settings.google_service_account_file is not None
            and settings.google_service_account_file.is_file()
        ),
    }


@router.post("/test-email")
def test_email(request: Request) -> dict:
    _require_local(request)
    settings = get_settings()
    try:
        send_test_email(settings)
    except MailConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except smtplib.SMTPAuthenticationError as exc:
        raise HTTPException(status_code=502, detail="SMTP authentication failed.") from exc
    except (smtplib.SMTPException, OSError) as exc:
        raise HTTPException(status_code=502, detail="SMTP test email failed.") from exc
    return {"status": "accepted", "message": "SMTP server accepted the test email."}


@router.post("/retry-failed")
def retry_failed(request: Request) -> dict:
    _require_local(request)
    settings = get_settings()
    if not settings.smtp_ready:
        raise HTTPException(status_code=503, detail="Fill the SMTP settings in .env first.")
    return {"queued": retry_failed_alerts(settings.database_path)}
