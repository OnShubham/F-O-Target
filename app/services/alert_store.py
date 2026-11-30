import hashlib
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def _connection(path: Path) -> Iterator[sqlite3.Connection]:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database(path: Path) -> None:
    with _connection(path) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS monitor_meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS monitor_state (
                script TEXT PRIMARY KEY,
                hit_boundary TEXT,
                level REAL,
                last_close REAL NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS alert_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_key TEXT NOT NULL UNIQUE,
                script TEXT NOT NULL,
                boundary TEXT NOT NULL,
                level REAL NOT NULL,
                today_close REAL NOT NULL,
                distance_percent REAL NOT NULL,
                workbook_saved_at TEXT NOT NULL,
                source_type TEXT NOT NULL DEFAULT 'excel',
                detected_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                attempts INTEGER NOT NULL DEFAULT 0,
                next_attempt_at TEXT NOT NULL,
                sent_at TEXT,
                last_error TEXT
            )
            """
        )
        columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(alert_events)")
        }
        if "source_type" not in columns:
            connection.execute(
                "ALTER TABLE alert_events ADD COLUMN source_type TEXT NOT NULL DEFAULT 'excel'"
            )


def _set_meta(connection: sqlite3.Connection, key: str, value: str) -> None:
    connection.execute(
        """
        INSERT INTO monitor_meta (key, value) VALUES (?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """,
        (key, value),
    )


def get_meta(path: Path, key: str) -> str | None:
    initialize_database(path)
    with _connection(path) as connection:
        row = connection.execute(
            "SELECT value FROM monitor_meta WHERE key = ?", (key,)
        ).fetchone()
        return row["value"] if row else None


def set_monitor_error(path: Path, message: str) -> None:
    initialize_database(path)
    with _connection(path) as connection:
        _set_meta(connection, "last_error", message)
        _set_meta(connection, "last_checked_at", _now())


def update_heartbeat(path: Path) -> None:
    initialize_database(path)
    with _connection(path) as connection:
        _set_meta(connection, "last_heartbeat_at", _now())


def record_snapshot(path: Path, snapshot: dict[str, Any], signature: str) -> int:
    """Store one saved workbook version and queue only newly entered hits."""
    initialize_database(path)
    with _connection(path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        previous_signature = connection.execute(
            "SELECT value FROM monitor_meta WHERE key = 'last_signature'"
        ).fetchone()
        if previous_signature and previous_signature["value"] == signature:
            return 0

        initialized = connection.execute(
            "SELECT value FROM monitor_meta WHERE key = 'initialized'"
        ).fetchone() is not None
        active_source = connection.execute(
            "SELECT value FROM monitor_meta WHERE key = 'active_source'"
        ).fetchone()
        if active_source is None or active_source["value"] != snapshot["source_type"]:
            initialized = False
        detected_at = _now()
        queued = 0

        for row in snapshot["rows"]:
            if not row["valid"]:
                continue

            script = row["script"]
            boundary = row["hit_boundary"]
            level = (
                row["lower_1"] if boundary == "Lower 1"
                else row["upper_1"] if boundary == "Upper 1"
                else None
            )
            previous = connection.execute(
                "SELECT hit_boundary, level FROM monitor_state WHERE script = ?",
                (script,),
            ).fetchone()

            newly_hit = boundary is not None and (
                previous is None
                or previous["hit_boundary"] != boundary
                or previous["level"] != level
            )
            if initialized and newly_hit:
                event_key = hashlib.sha256(
                    f"{signature}|{script}|{boundary}|{level}".encode("utf-8")
                ).hexdigest()
                result = connection.execute(
                    """
                    INSERT OR IGNORE INTO alert_events (
                        event_key, script, boundary, level, today_close,
                        distance_percent, workbook_saved_at, source_type,
                        detected_at, next_attempt_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        event_key, script, boundary, level, row["today_close"],
                        row["distance_percent"], snapshot["last_saved"],
                        snapshot["source_type"], detected_at, detected_at,
                    ),
                )
                queued += result.rowcount

            connection.execute(
                """
                INSERT INTO monitor_state (
                    script, hit_boundary, level, last_close, updated_at
                ) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(script) DO UPDATE SET
                    hit_boundary = excluded.hit_boundary,
                    level = excluded.level,
                    last_close = excluded.last_close,
                    updated_at = excluded.updated_at
                """,
                (script, boundary, level, row["today_close"], detected_at),
            )

        _set_meta(connection, "initialized", "1")
        _set_meta(connection, "active_source", snapshot["source_type"])
        _set_meta(connection, "last_signature", signature)
        _set_meta(connection, "last_checked_at", detected_at)
        _set_meta(connection, "last_processed_at", detected_at)
        _set_meta(connection, "last_workbook_saved_at", snapshot["last_saved"])
        _set_meta(connection, "last_error", "")
        return queued


def claim_due_alert(path: Path) -> dict[str, Any] | None:
    initialize_database(path)
    with _connection(path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        now = _now()
        stale = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat(
            timespec="seconds"
        )
        connection.execute(
            """
            UPDATE alert_events SET status = 'pending'
            WHERE status = 'sending' AND next_attempt_at <= ?
            """,
            (stale,),
        )
        row = connection.execute(
            """
            SELECT * FROM alert_events
            WHERE status = 'pending' AND next_attempt_at <= ?
            ORDER BY id LIMIT 1
            """,
            (now,),
        ).fetchone()
        if row is None:
            return None
        connection.execute(
            """
            UPDATE alert_events
            SET status = 'sending', attempts = attempts + 1,
                next_attempt_at = ?, last_error = NULL
            WHERE id = ?
            """,
            (now, row["id"]),
        )
        updated = connection.execute(
            "SELECT * FROM alert_events WHERE id = ?", (row["id"],)
        ).fetchone()
        return dict(updated)


def mark_sent(path: Path, alert_id: int) -> None:
    with _connection(path) as connection:
        connection.execute(
            """
            UPDATE alert_events SET status = 'sent', sent_at = ?, last_error = NULL
            WHERE id = ?
            """,
            (_now(), alert_id),
        )


def mark_delivery_failure(
    path: Path, alert_id: int, attempts: int, message: str, retryable: bool
) -> None:
    should_retry = retryable and attempts < 5
    delay = min(60 * (2 ** max(attempts - 1, 0)), 3600)
    next_attempt = (datetime.now(timezone.utc) + timedelta(seconds=delay)).isoformat(
        timespec="seconds"
    )
    with _connection(path) as connection:
        connection.execute(
            """
            UPDATE alert_events
            SET status = ?, next_attempt_at = ?, last_error = ?
            WHERE id = ?
            """,
            ("pending" if should_retry else "failed", next_attempt, message, alert_id),
        )


def list_alerts(path: Path, limit: int = 100) -> list[dict[str, Any]]:
    initialize_database(path)
    with _connection(path) as connection:
        rows = connection.execute(
            """
            SELECT id, script, boundary, level, today_close, distance_percent,
                   workbook_saved_at, detected_at, status, attempts, sent_at,
                   last_error, source_type
            FROM alert_events ORDER BY id DESC LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]


def retry_failed_alerts(path: Path) -> int:
    initialize_database(path)
    with _connection(path) as connection:
        result = connection.execute(
            """
            UPDATE alert_events
            SET status = 'pending', attempts = 0, next_attempt_at = ?,
                last_error = NULL
            WHERE status = 'failed'
            """,
            (_now(),),
        )
        return result.rowcount


def monitor_status(path: Path) -> dict[str, Any]:
    initialize_database(path)
    with _connection(path) as connection:
        meta = {
            row["key"]: row["value"]
            for row in connection.execute("SELECT key, value FROM monitor_meta")
        }
        counts = {
            row["status"]: row["count"]
            for row in connection.execute(
                "SELECT status, COUNT(*) AS count FROM alert_events GROUP BY status"
            )
        }
    return {
        "initialized": meta.get("initialized") == "1",
        "active_source": meta.get("active_source"),
        "last_checked_at": meta.get("last_checked_at"),
        "last_heartbeat_at": meta.get("last_heartbeat_at"),
        "last_processed_at": meta.get("last_processed_at"),
        "last_workbook_saved_at": meta.get("last_workbook_saved_at"),
        "last_error": meta.get("last_error") or None,
        "alert_counts": counts,
    }
