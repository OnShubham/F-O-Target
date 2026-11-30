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


class MonitorIntegrationTests(unittest.TestCase):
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
