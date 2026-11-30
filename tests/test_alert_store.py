import tempfile
import unittest
from pathlib import Path

from app.services.alert_store import (
    claim_due_alert,
    list_alerts,
    mark_delivery_failure,
    mark_sent,
    record_snapshot,
    retry_failed_alerts,
)
from app.services.trigger import check_trigger


def snapshot(close: float, lower: float = 100.0, source_type: str = "excel") -> dict:
    row = {
        "script": "EXAMPLE",
        "valid": True,
        "lower_1": lower,
        "upper_1": 120.0,
        "today_close": close,
    }
    row.update(check_trigger(row, 0.5))
    return {
        "last_saved": "2026-11-30T12:00:00+05:30",
        "source_type": source_type,
        "rows": [row],
    }


class AlertStoreTests(unittest.TestCase):
    def test_switching_sources_sets_a_fresh_baseline(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "alerts.sqlite3"
            self.assertEqual(record_snapshot(database, snapshot(110), "excel-1"), 0)
            self.assertEqual(
                record_snapshot(
                    database, snapshot(100, source_type="google_sheets"), "google-1"
                ),
                0,
            )
            self.assertEqual(list_alerts(database), [])
            self.assertEqual(
                record_snapshot(
                    database, snapshot(110, source_type="google_sheets"), "google-2"
                ),
                0,
            )
            self.assertEqual(
                record_snapshot(
                    database, snapshot(100, source_type="google_sheets"), "google-3"
                ),
                1,
            )
            self.assertEqual(list_alerts(database)[0]["source_type"], "google_sheets")

    def test_baseline_transition_and_deduplication(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "alerts.sqlite3"

            self.assertEqual(record_snapshot(database, snapshot(100.0), "save-1"), 0)
            self.assertEqual(list_alerts(database), [])

            self.assertEqual(record_snapshot(database, snapshot(110.0), "save-2"), 0)
            self.assertEqual(record_snapshot(database, snapshot(100.2), "save-3"), 1)
            self.assertEqual(record_snapshot(database, snapshot(100.2), "save-3"), 0)
            self.assertEqual(record_snapshot(database, snapshot(100.2), "save-4"), 0)
            self.assertEqual(len(list_alerts(database)), 1)

            alert = claim_due_alert(database)
            self.assertIsNotNone(alert)
            self.assertEqual(alert["script"], "EXAMPLE")
            self.assertEqual(alert["boundary"], "Lower 1")
            mark_sent(database, alert["id"])
            self.assertEqual(list_alerts(database)[0]["status"], "sent")

            self.assertEqual(record_snapshot(database, snapshot(110.0), "save-5"), 0)
            self.assertEqual(record_snapshot(database, snapshot(100.2), "save-6"), 1)
            self.assertEqual(len(list_alerts(database)), 2)

            second = claim_due_alert(database)
            mark_delivery_failure(
                database, second["id"], second["attempts"],
                "SMTP authentication failed", False,
            )
            self.assertEqual(list_alerts(database)[0]["status"], "failed")
            self.assertEqual(retry_failed_alerts(database), 1)
            self.assertEqual(list_alerts(database)[0]["status"], "pending")


if __name__ == "__main__":
    unittest.main()
