import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env", override=False)


def _project_path(value: str) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else PROJECT_ROOT / path


def _float_setting(name: str, default: str, minimum: float, maximum: float) -> float:
    value = float(os.getenv(name, default))
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}.")
    return value


def _int_setting(name: str, default: str, minimum: int, maximum: int) -> int:
    value = int(os.getenv(name, default))
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}.")
    return value


@dataclass(frozen=True)
class Settings:
    workbook_path: Path
    database_path: Path
    tolerance_percent: float
    poll_seconds: int
    smtp_host: str
    smtp_port: int
    smtp_security: str
    smtp_username: str
    smtp_password: str
    smtp_from: str
    smtp_to: str
    smtp_timeout_seconds: int
    data_source: str = "excel"
    google_sheet_id: str = ""
    google_sheet_tab: str = "Range filter (monthly trade type)"
    google_service_account_file: Path | None = None
    google_api_timeout_seconds: int = 15

    @property
    def smtp_ready(self) -> bool:
        return all(
            (self.smtp_host, self.smtp_username, self.smtp_password,
             self.smtp_from, self.smtp_to)
        )


def get_settings() -> Settings:
    security = os.getenv("SMTP_SECURITY", "ssl").strip().lower()
    if security not in {"ssl", "starttls"}:
        raise ValueError("SMTP_SECURITY must be ssl or starttls.")
    data_source = os.getenv("DATA_SOURCE", "excel").strip().lower()
    if data_source not in {"excel", "google_sheets"}:
        raise ValueError("DATA_SOURCE must be excel or google_sheets.")
    credential_file = os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE", "").strip()

    return Settings(
        workbook_path=_project_path(
            os.getenv(
                "WORKBOOK_PATH",
                "app/doc/Sunil FnO decoding bhavcopy Monthly.xlsx",
            )
        ),
        database_path=_project_path(os.getenv("DATABASE_PATH", "data/alerts.sqlite3")),
        tolerance_percent=_float_setting("ALERT_TOLERANCE_PERCENT", "0.5", 0, 10),
        poll_seconds=_int_setting("MONITOR_POLL_SECONDS", "60", 5, 3600),
        smtp_host=os.getenv("SMTP_HOST", "").strip(),
        smtp_port=_int_setting("SMTP_PORT", "465", 1, 65535),
        smtp_security=security,
        smtp_username=os.getenv("SMTP_USERNAME", "").strip(),
        smtp_password=os.getenv("SMTP_PASSWORD", ""),
        smtp_from=os.getenv("SMTP_FROM", "").strip(),
        smtp_to=os.getenv("SMTP_TO", "").strip(),
        smtp_timeout_seconds=_int_setting("SMTP_TIMEOUT_SECONDS", "15", 1, 120),
        data_source=data_source,
        google_sheet_id=os.getenv("GOOGLE_SHEET_ID", "").strip(),
        google_sheet_tab=os.getenv(
            "GOOGLE_SHEET_TAB", "Range filter (monthly trade type)"
        ).strip(),
        google_service_account_file=(
            _project_path(credential_file) if credential_file else None
        ),
        google_api_timeout_seconds=_int_setting(
            "GOOGLE_API_TIMEOUT_SECONDS", "15", 1, 120
        ),
    )
