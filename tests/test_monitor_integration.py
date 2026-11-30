import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from openpyxl import Workbook, load_workbook

from app.core.config import Settings
from app.services.alert_store import list_alerts
from app.services.monitor import run_cycle
from app.services.range_parser import build_snapshot


class MonitorIntegrationTests(unittest.TestCase):
    def test_google_sheet_transition_sends_once(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            settings = Settings(
                workbook_path=root / "unused.xlsx",
                database_path=root / "alerts.sqlite3",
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
                data_source="google_sheets",
                google_sheet_id="sheet-id",
            )

            def sheet_snapshot(close: float) -> dict:
                return build_snapshot(
                    [
                        ["Expiry"],
                        ["Script", "Lower 1", "Upper 1", "Today CLOSE"],
                        ["EXAMPLE", 100, 120, close],
                    ],
                    settings.google_sheet_tab, 0.5, "google_sheets",
                    "2026-11-30T12:00:00+05:30",
                )

            with patch(
                "app.services.monitor.read_source_ranges",
                side_effect=[sheet_snapshot(110), sheet_snapshot(100.2), sheet_snapshot(100.2)],
            ), patch("app.services.monitor.send_alert_email") as send:
                run_cycle(settings)
                self.assertEqual(list_alerts(settings.database_path), [])
                run_cycle(settings)
                run_cycle(settings)
                self.assertEqual(send.call_count, 1)
                self.assertEqual(list_alerts(settings.database_path)[0]["status"], "sent")

    def test_saved_price_transition_sends_once(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workbook_path = root / "ranges.xlsx"
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = "Range filter (monthly trade typ"
            sheet.append(["Expiry"])
            sheet.append(["Script", "Lower 1", "Upper 1", "Today CLOSE"])
            sheet.append(["EXAMPLE", 100, 120, 110])
            workbook.save(workbook_path)
            os.utime(workbook_path, (time.time() - 10, time.time() - 10))

            settings = Settings(
                workbook_path=workbook_path,
                database_path=root / "alerts.sqlite3",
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

            with patch("app.services.monitor.send_alert_email") as send:
                run_cycle(settings)
                self.assertEqual(list_alerts(settings.database_path), [])
                send.assert_not_called()

                workbook = load_workbook(workbook_path)
                workbook.active["D3"] = 100.2
                workbook.save(workbook_path)
                os.utime(workbook_path, (time.time() - 5, time.time() - 5))

                run_cycle(settings)
                self.assertEqual(send.call_count, 1)
                self.assertEqual(list_alerts(settings.database_path)[0]["status"], "sent")

                run_cycle(settings)
                self.assertEqual(send.call_count, 1)
                self.assertEqual(len(list_alerts(settings.database_path)), 1)


if __name__ == "__main__":
    unittest.main()
