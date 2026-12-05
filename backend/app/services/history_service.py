"""SQLite metadata-only conversion history store."""

from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path
from typing import Any


class HistoryService:
    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._lock = threading.Lock()
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS history (
                    id TEXT PRIMARY KEY,
                    job_id TEXT NOT NULL,
                    item_id TEXT NOT NULL,
                    display_name TEXT NOT NULL,
                    input_format TEXT NOT NULL,
                    output_format TEXT NOT NULL,
                    status TEXT NOT NULL,
                    input_bytes INTEGER NOT NULL,
                    output_bytes INTEGER NOT NULL DEFAULT 0,
                    duration_ms INTEGER NOT NULL DEFAULT 0,
                    error_summary TEXT NOT NULL DEFAULT '',
                    warning TEXT NOT NULL DEFAULT '',
                    output_filename TEXT NOT NULL DEFAULT '',
                    output_available INTEGER NOT NULL DEFAULT 0,
                    created_at REAL NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_history_created_at ON history (created_at DESC)")
            conn.commit()

    def record(self, entry: dict[str, Any]) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO history (
                    id, job_id, item_id, display_name, input_format, output_format,
                    status, input_bytes, output_bytes, duration_ms, error_summary,
                    warning, output_filename, output_available, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry["id"],
                    entry["job_id"],
                    entry["item_id"],
                    entry["display_name"],
                    entry["input_format"],
                    entry["output_format"],
                    entry["status"],
                    int(entry.get("input_bytes", 0)),
                    int(entry.get("output_bytes", 0)),
                    int(entry.get("duration_ms", 0)),
                    entry.get("error_summary", "")[:240],
                    entry.get("warning", "")[:240],
                    entry.get("output_filename", ""),
                    1 if entry.get("output_available") else 0,
                    float(entry.get("created_at", time.time())),
                ),
            )
            conn.commit()

    def list(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        query: str = "",
        status: str = "",
    ) -> dict[str, Any]:
        limit = max(1, min(limit, 200))
        offset = max(0, offset)
        clauses: list[str] = []
        params: list[Any] = []
        if query.strip():
            clauses.append("(display_name LIKE ? OR input_format LIKE ? OR output_format LIKE ?)")
            like = f"%{query.strip()}%"
            params.extend([like, like, like])
        if status.strip():
            clauses.append("status = ?")
            params.append(status.strip())
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._lock, self._connect() as conn:
            total = conn.execute(f"SELECT COUNT(*) FROM history {where}", params).fetchone()[0]
            rows = conn.execute(
                f"SELECT * FROM history {where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
                [*params, limit, offset],
            ).fetchall()
        return {
            "items": [dict(row) for row in rows],
            "total": int(total),
            "limit": limit,
            "offset": offset,
        }

    def get(self, entry_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM history WHERE id = ?", (entry_id,)).fetchone()
            return dict(row) if row else None

    def mark_output_expired(self, job_id: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("UPDATE history SET output_available = 0 WHERE job_id = ?", (job_id,))
            conn.commit()

    def mark_output_available(self, item_id: str, available: bool) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("UPDATE history SET output_available = ? WHERE item_id = ?", (1 if available else 0, item_id))
            conn.commit()

    def delete_one(self, entry_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM history WHERE id = ?", (entry_id,)).fetchone()
            if not row:
                return None
            conn.execute("DELETE FROM history WHERE id = ?", (entry_id,))
            conn.commit()
            return dict(row)

    def clear(self) -> int:
        with self._lock, self._connect() as conn:
            count = conn.execute("SELECT COUNT(*) FROM history").fetchone()[0]
            conn.execute("DELETE FROM history")
            conn.commit()
            return int(count)
