import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.core.config import Settings
from app.services.mailer import send_test_email


class MailerTests(unittest.TestCase):
    def test_test_email_uses_configured_recipient_and_ssl(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(
                workbook_path=Path(directory) / "book.xlsx",
                database_path=Path(directory) / "alerts.sqlite3",
                tolerance_percent=0.5,
                poll_seconds=60,
                smtp_host="smtp.example.com",
                smtp_port=465,
                smtp_security="ssl",
                smtp_username="sender@example.com",
                smtp_password="example-secret",
                smtp_from="sender@example.com",
                smtp_to="recipient@example.com",
                smtp_timeout_seconds=15,
            )
            with patch("app.services.mailer.smtplib.SMTP_SSL") as smtp:
                smtp.return_value.send_message.return_value = {}
                send_test_email(settings)

            smtp.assert_called_once()
            kwargs = smtp.call_args.kwargs
            self.assertEqual(kwargs["timeout"], 15)
            sent = smtp.return_value.send_message
            self.assertEqual(sent.call_args.kwargs["to_addrs"], ["recipient@example.com"])

    def test_starttls_is_enabled_before_login(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(
                workbook_path=Path(directory) / "book.xlsx",
                database_path=Path(directory) / "alerts.sqlite3",
                tolerance_percent=0.5,
                poll_seconds=60,
                smtp_host="smtp.example.com",
                smtp_port=587,
                smtp_security="starttls",
                smtp_username="sender@example.com",
                smtp_password="example-secret",
                smtp_from="sender@example.com",
                smtp_to="recipient@example.com",
                smtp_timeout_seconds=15,
            )
            with patch("app.services.mailer.smtplib.SMTP") as smtp:
                smtp.return_value.send_message.return_value = {}
                send_test_email(settings)

            calls = [call[0] for call in smtp.return_value.method_calls]
            self.assertLess(calls.index("starttls"), calls.index("login"))


if __name__ == "__main__":
    unittest.main()
