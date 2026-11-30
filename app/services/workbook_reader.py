from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from app.services.range_parser import build_snapshot


WORKBOOK_PATH = (
    Path(__file__).resolve().parents[1]
    / "doc"
    / "Sunil FnO decoding bhavcopy Monthly.xlsx"
)
SHEET_NAME = "Range filter (monthly trade typ"


def read_ranges(
    tolerance_percent: float = 0.5,
    workbook_path: Path = WORKBOOK_PATH,
) -> dict[str, Any]:
    workbook = load_workbook(workbook_path, read_only=True, data_only=True)
    try:
        if SHEET_NAME not in workbook:
            raise ValueError(f"Worksheet '{SHEET_NAME}' was not found.")
        sheet = workbook[SHEET_NAME]
        source_timestamp = datetime.fromtimestamp(
            workbook_path.stat().st_mtime
        ).astimezone().isoformat()
        return build_snapshot(
            sheet.iter_rows(min_row=1, max_col=4, values_only=True),
            SHEET_NAME,
            tolerance_percent,
            "excel",
            source_timestamp,
        )
    finally:
        workbook.close()
