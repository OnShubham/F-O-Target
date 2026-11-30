from datetime import datetime
from urllib.parse import quote

import requests
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account

from app.core.config import Settings
from app.services.range_parser import build_snapshot


SHEETS_READ_SCOPE = "https://www.googleapis.com/auth/spreadsheets.readonly"


def read_google_sheet(settings: Settings, tolerance_percent: float) -> dict:
    if not settings.google_sheet_id:
        raise ValueError("Set GOOGLE_SHEET_ID in .env.")
    if not settings.google_sheet_tab:
        raise ValueError("Set GOOGLE_SHEET_TAB in .env.")
    if settings.google_service_account_file is None:
        raise ValueError("Set GOOGLE_SERVICE_ACCOUNT_FILE in .env.")
    if not settings.google_service_account_file.is_file():
        raise ValueError(
            "Google service account file was not found. Put its JSON key at "
            "GOOGLE_SERVICE_ACCOUNT_FILE."
        )

    try:
        credentials = service_account.Credentials.from_service_account_file(
            settings.google_service_account_file,
            scopes=[SHEETS_READ_SCOPE],
        )
    except (OSError, ValueError, GoogleAuthError) as exc:
        raise ValueError("Google service account file could not be loaded.") from exc

    escaped_tab = settings.google_sheet_tab.replace("'", "''")
    a1_range = f"'{escaped_tab}'!A:D"
    url = (
        "https://sheets.googleapis.com/v4/spreadsheets/"
        f"{quote(settings.google_sheet_id, safe='')}/values/"
        f"{quote(a1_range, safe='')}"
    )
    try:
        with AuthorizedSession(
            credentials, refresh_timeout=settings.google_api_timeout_seconds
        ) as session:
            response = session.get(
                url,
                params={"valueRenderOption": "UNFORMATTED_VALUE"},
                timeout=settings.google_api_timeout_seconds,
            )
            if response.status_code == 403:
                raise ValueError(
                    "Google Sheets access denied. Share the Sheet with the service "
                    "account as Viewer and enable the Google Sheets API."
                )
            if response.status_code == 404:
                raise ValueError("Google Sheet or tab was not found.")
            response.raise_for_status()
            values = response.json().get("values", [])
    except (requests.RequestException, GoogleAuthError) as exc:
        raise ValueError(
            f"Google Sheets request failed ({type(exc).__name__})."
        ) from exc

    checked_at = datetime.now().astimezone().isoformat()
    return build_snapshot(
        values,
        settings.google_sheet_tab,
        tolerance_percent,
        "google_sheets",
        checked_at,
        f"https://docs.google.com/spreadsheets/d/{settings.google_sheet_id}/edit",
    )
