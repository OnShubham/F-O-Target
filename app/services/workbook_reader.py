from datetime import datetime
from math import isfinite
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from app.services.trigger import check_trigger


WORKBOOK_PATH = (
    Path(__file__).resolve().parents[1]
    / "doc"
    / "Sunil FnO decoding bhavcopy Monthly.xlsx"
)
SHEET_NAME = "Range filter (monthly trade typ"
REQUIRED_HEADERS = ("Script", "Lower 1", "Upper 1", "Today CLOSE")


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if isfinite(number) else None


def read_ranges(
    tolerance_percent: float = 0.5,
    workbook_path: Path = WORKBOOK_PATH,
) -> dict[str, Any]:
    workbook = load_workbook(workbook_path, read_only=True, data_only=True)
    try:
        if SHEET_NAME not in workbook:
            raise ValueError(f"Worksheet '{SHEET_NAME}' was not found.")

        sheet = workbook[SHEET_NAME]
        headers = next(sheet.iter_rows(min_row=2, max_row=2, values_only=True))
        columns = {
            str(value).strip().casefold(): index
            for index, value in enumerate(headers)
            if value is not None
        }
        missing = [
            header for header in REQUIRED_HEADERS if header.casefold() not in columns
        ]
        if missing:
            raise ValueError(f"Missing worksheet columns: {', '.join(missing)}")

        def cell(row: tuple[Any, ...], header: str) -> Any:
            index = columns[header.casefold()]
            return row[index] if index < len(row) else None

        rows = []
        for row_number, row in enumerate(
            sheet.iter_rows(min_row=3, values_only=True), start=3
        ):
            symbol = cell(row, "Script")
            if symbol is None or not str(symbol).strip():
                continue

            lower = _number(cell(row, "Lower 1"))
            upper = _number(cell(row, "Upper 1"))
            today_close = _number(cell(row, "Today CLOSE"))
            rows.append(
                {
                    "row_number": row_number,
                    "script": str(symbol).strip(),
                    "lower_1": lower,
                    "upper_1": upper,
                    "today_close": today_close,
                    "valid": (
                        lower is not None
                        and upper is not None
                        and today_close is not None
                        and 0 < lower <= upper
                        and today_close > 0
                    ),
                }
            )
            rows[-1].update(check_trigger(rows[-1], tolerance_percent))
    finally:
        workbook.close()

    valid_count = sum(row["valid"] for row in rows)
    hit_count = sum(row["trigger_hit"] for row in rows)
    return {
        "sheet": SHEET_NAME,
        "tolerance_percent": tolerance_percent,
        "checked_at": datetime.now().astimezone().isoformat(),
        "last_saved": datetime.fromtimestamp(
            workbook_path.stat().st_mtime
        ).astimezone().isoformat(),
        "total": len(rows),
        "valid": valid_count,
        "unavailable": len(rows) - valid_count,
        "hits": hit_count,
        "rows": rows,
    }
