import smtplib
import ssl
from datetime import datetime
from email.message import EmailMessage
from zoneinfo import ZoneInfo

from app.core.config import Settings


IST = ZoneInfo("Asia/Kolkata")


class MailConfigurationError(ValueError):
    pass


def _send(message: EmailMessage, settings: Settings) -> None:
    if not settings.smtp_ready:
        raise MailConfigurationError(
            "Fill SMTP_HOST, SMTP_USERNAME, SMTP_PASSWORD, SMTP_FROM, and SMTP_TO in .env."
        )

    context = ssl.create_default_context()
    if settings.smtp_security == "ssl":
        server = smtplib.SMTP_SSL(
            settings.smtp_host,
            settings.smtp_port,
            timeout=settings.smtp_timeout_seconds,
            context=context,
        )
    else:
        server = smtplib.SMTP(
            settings.smtp_host,
            settings.smtp_port,
            timeout=settings.smtp_timeout_seconds,
        )

    with server:
        if settings.smtp_security == "starttls":
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
        server.login(settings.smtp_username, settings.smtp_password)
        refused = server.send_message(
            message,
            from_addr=settings.smtp_from,
            to_addrs=[settings.smtp_to],
        )
        if refused:
            raise smtplib.SMTPRecipientsRefused(refused)


def send_alert_email(alert: dict, settings: Settings) -> None:
    detected = datetime.fromisoformat(alert["detected_at"]).astimezone(IST)
    saved = datetime.fromisoformat(alert["workbook_saved_at"]).astimezone(IST)
    source_type = alert.get("source_type", "excel")
    source_label = (
        "Google Sheet checked" if source_type == "google_sheets"
        else "Workbook saved"
    )
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = settings.smtp_to
    message["Subject"] = f"F&O alert: {alert['script']} near {alert['boundary']}"
    message.set_content(
        f"Script: {alert['script']}\n"
        f"Alert ID: {alert['id']}\n"
        f"Trigger: Near {alert['boundary']}\n"
        f"Level: {alert['level']:,.2f}\n"
        f"Today CLOSE: {alert['today_close']:,.2f}\n"
        f"Gap: {alert['distance_percent']:.3f}%\n"
        f"Alert tolerance: {settings.tolerance_percent:g}%\n"
        f"Detected: {detected:%d %b %Y, %I:%M:%S %p} IST\n"
        f"{source_label}: {saved:%d %b %Y, %I:%M:%S %p} IST\n\n"
        f"This alert uses values from the {source_type.replace('_', ' ')} source."
    )
    _send(message, settings)


def send_test_email(settings: Settings) -> None:
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = settings.smtp_to
    message["Subject"] = "F&O Target: SMTP test"
    message.set_content(
        "This is a test email from F&O Target.\n"
        "If you received it, the SMTP settings can send to this inbox."
    )
    _send(message, settings)
