import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.core.config import get_settings
from app.services.google_sheet_reader import read_google_sheet
from app.services.range_parser import build_snapshot
from app.services.source_reader import google_snapshot_signature


VALUES = [
    ["Monthly expiry"],
    ["Script", "Lower 1", "Upper 1", "Today CLOSE"],
    ["ALPHA", 100, 120, 110],
    ["BETA", 200, 220, 200.5],
    ["GAMMA", 300, 320],
]


class GoogleSheetReaderTests(unittest.TestCase):
    def test_ragged_sheet_rows_and_value_signature(self) -> None:
        snapshot = build_snapshot(
            VALUES, "Range filter (monthly trade type)", 0.5,
            "google_sheets", "2026-11-30T12:00:00+05:30",
        )
        self.assertEqual((snapshot["total"], snapshot["valid"], snapshot["hits"]), (3, 2, 1))
        self.assertEqual(snapshot["rows"][1]["hit_boundary"], "Lower 1")
        self.assertFalse(snapshot["rows"][2]["valid"])

        settings = SimpleNamespace(
            google_sheet_id="sheet-id",
            google_sheet_tab="Range filter (monthly trade type)",
            tolerance_percent=0.5,
        )
        first = google_snapshot_signature(settings, snapshot)
        snapshot["last_saved"] = "2026-11-30T12:01:00+05:30"
        self.assertEqual(google_snapshot_signature(settings, snapshot), first)
        snapshot["rows"][1]["today_close"] = 205.0
        self.assertNotEqual(google_snapshot_signature(settings, snapshot), first)

    def test_reader_uses_viewer_credentials_and_reads_values(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            key_path = Path(directory) / "key.json"
            key_path.write_text("{}", encoding="utf-8")
            settings = replace(
                get_settings(), data_source="google_sheets",
                google_sheet_id="sheet-id",
                google_sheet_tab="Range filter (monthly trade type)",
                google_service_account_file=key_path,
            )
            response = MagicMock(status_code=200)
            response.json.return_value = {"values": VALUES}
            session = MagicMock()
            session.__enter__.return_value.get.return_value = response
            with patch(
                "app.services.google_sheet_reader.service_account.Credentials.from_service_account_file"
            ) as credentials, patch(
                "app.services.google_sheet_reader.AuthorizedSession", return_value=session
            ):
                snapshot = read_google_sheet(settings, 0.5)
            credentials.assert_called_once()
            self.assertEqual(snapshot["source_type"], "google_sheets")
            self.assertEqual(snapshot["hits"], 1)
            request_url = session.__enter__.return_value.get.call_args.args[0]
            self.assertIn("sheet-id", request_url)
            self.assertIn("values", request_url)

    def test_missing_key_has_actionable_error(self) -> None:
        settings = replace(
            get_settings(), data_source="google_sheets",
            google_service_account_file=Path("missing-google-key.json"),
        )
        with self.assertRaisesRegex(ValueError, "service account file was not found"):
            read_google_sheet(settings, 0.5)


if __name__ == "__main__":
    unittest.main()
