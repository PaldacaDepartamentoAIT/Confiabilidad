import json
import sqlite3
from pathlib import Path
from typing import Any

_SCHEMA = """
CREATE TABLE IF NOT EXISTS health_checks (
    journal_id INTEGER PRIMARY KEY AUTOINCREMENT,
    slot TEXT NOT NULL UNIQUE,
    http_status INTEGER,
    available INTEGER NOT NULL DEFAULT 0,
    database_status TEXT NOT NULL DEFAULT 'unknown',
    cache_status TEXT NOT NULL DEFAULT 'unknown',
    queue_status TEXT NOT NULL DEFAULT 'unknown',
    failure_kind TEXT NOT NULL DEFAULT '',
    synced INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS recipient_copies (
    copy_id INTEGER PRIMARY KEY CHECK (copy_id = 1),
    emails_json TEXT NOT NULL
);
"""


class Journal:
    def __init__(self, path: str) -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(str(self._path))
        self._connection.executescript(_SCHEMA)
        self._connection.commit()

    def close(self) -> None:
        self._connection.close()

    def record(
        self,
        *,
        slot: str,
        http_status: int | None,
        available: bool,
        database_status: str,
        cache_status: str,
        queue_status: str,
        failure_kind: str = "",
    ) -> None:
        self._connection.execute(
            "INSERT OR REPLACE INTO health_checks "
            "(slot, http_status, available, database_status, "
            "cache_status, queue_status, failure_kind, synced) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, 0)",
            (
                slot,
                http_status,
                int(available),
                database_status,
                cache_status,
                queue_status,
                failure_kind,
            ),
        )
        self._connection.commit()

    def unsynced(self, limit: int = 100) -> list[dict[str, Any]]:
        cursor = self._connection.execute(
            "SELECT journal_id, slot, http_status, available, database_status, "
            "cache_status, queue_status, failure_kind "
            "FROM health_checks WHERE synced = 0 ORDER BY slot LIMIT ?",
            (limit,),
        )
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]

    def mark_synced(self, journal_ids: list[int]) -> None:
        self._connection.executemany(
            "UPDATE health_checks SET synced = 1 WHERE journal_id = ?",
            [(journal_id,) for journal_id in journal_ids],
        )
        self._connection.commit()

    def save_recipients(self, emails: list[str]) -> None:
        self._connection.execute(
            "INSERT OR REPLACE INTO recipient_copies (copy_id, emails_json) VALUES (1, ?)",
            (json.dumps(emails),),
        )
        self._connection.commit()

    def load_recipients(self) -> list[str]:
        cursor = self._connection.execute(
            "SELECT emails_json FROM recipient_copies WHERE copy_id = 1"
        )
        row = cursor.fetchone()
        if row is None:
            return []
        emails: list[str] = json.loads(row[0])
        return emails
