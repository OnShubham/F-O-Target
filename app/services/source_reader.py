import hashlib
import json

from app.core.config import Settings
from app.services.google_sheet_reader import read_google_sheet
from app.services.workbook_reader import read_ranges


def read_source_ranges(settings: Settings, tolerance_percent: float) -> dict:
    if settings.data_source == "google_sheets":
        return read_google_sheet(settings, tolerance_percent)
    return read_ranges(tolerance_percent, settings.workbook_path)


def google_snapshot_signature(settings: Settings, snapshot: dict) -> str:
    values = [
        (row["script"], row["lower_1"], row["upper_1"], row["today_close"])
        for row in snapshot["rows"]
    ]
    payload = json.dumps(
        [settings.google_sheet_id, settings.google_sheet_tab,
         settings.tolerance_percent, values],
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )
    return "google_sheets:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()
