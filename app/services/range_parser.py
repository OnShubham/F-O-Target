from datetime import datetime
from math import isfinite
from typing import Any, Iterable

from app.services.trigger import check_trigger


REQUIRED_HEADERS = ("Script", "Lower 1", "Upper 1", "Today CLOSE")


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if isfinite(number) else None


def build_snapshot(
    values: Iterable[tuple[Any, ...] | list[Any]],
    sheet_name: str,
    tolerance_percent: float,
    source_type: str,
    source_timestamp: str,
    source_url: str | None = None,
) -> dict[str, Any]:
    iterator = iter(values)
    next(iterator, None)  # Row 1 contains the expiry note.
    headers = next(iterator, None)
    if headers is None:
        raise ValueError(f"Worksheet '{sheet_name}' has no header row.")

    columns = {
        str(value).strip().casefold(): index
        for index, value in enumerate(headers)
        if value is not None
    }
    missing = [header for header in REQUIRED_HEADERS if header.casefold() not in columns]
    if missing:
        raise ValueError(f"Missing worksheet columns: {', '.join(missing)}")

    def cell(row: tuple[Any, ...] | list[Any], header: str) -> Any:
        index = columns[header.casefold()]
        return row[index] if index < len(row) else None

    rows = []
    for row_number, row in enumerate(iterator, start=3):
        symbol = cell(row, "Script")
        if symbol is None or not str(symbol).strip():
            continue

        lower = _number(cell(row, "Lower 1"))
        upper = _number(cell(row, "Upper 1"))
        today_close = _number(cell(row, "Today CLOSE"))
        parsed = {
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
        parsed.update(check_trigger(parsed, tolerance_percent))
        rows.append(parsed)

    return {
        "sheet": sheet_name,
        "source_type": source_type,
        "source_url": source_url,
        "tolerance_percent": tolerance_percent,
        "checked_at": datetime.now().astimezone().isoformat(),
        "last_saved": source_timestamp,
        "total": len(rows),
        "valid": sum(row["valid"] for row in rows),
        "unavailable": sum(not row["valid"] for row in rows),
        "hits": sum(row["trigger_hit"] for row in rows),
        "rows": rows,
    }
