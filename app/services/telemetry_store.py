import json
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PendingMessage:
    spool_id: str
    topic: str
    payload: bytes
    received_ns: int


class TelemetryStore:
    """Spool, ledger de idempotencia y registro de tipos en SQLite."""

    def __init__(self, path: str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=0.25)
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA synchronous=NORMAL")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS pending_message (
                    spool_id TEXT PRIMARY KEY,
                    topic TEXT NOT NULL,
                    payload BLOB NOT NULL,
                    received_ns INTEGER NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    next_attempt REAL NOT NULL DEFAULT 0,
                    last_error TEXT NULL,
                    created_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS ix_pending_next_attempt
                    ON pending_message(next_attempt);
                CREATE TABLE IF NOT EXISTS processed_message (
                    message_id TEXT PRIMARY KEY,
                    processed_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS field_type (
                    measurement TEXT NOT NULL,
                    variable TEXT NOT NULL,
                    value_type TEXT NOT NULL,
                    PRIMARY KEY (measurement, variable)
                );
                """
            )

    def save_pending(
        self,
        spool_id: str,
        topic: str,
        payload: bytes,
        received_ns: int,
        error: str,
        delay_seconds: float = 0,
    ) -> None:
        with self._lock, self._connect() as connection:
            existing = connection.execute(
                "SELECT attempts FROM pending_message WHERE spool_id = ?", (spool_id,)
            ).fetchone()
            previous_attempts = int(existing[0]) if existing else 0
            progressive_delay = min(
                delay_seconds * (2 ** min(previous_attempts, 6)), 300
            )
            connection.execute(
                """
                INSERT INTO pending_message(
                    spool_id, topic, payload, received_ns, attempts,
                    next_attempt, last_error, created_at
                ) VALUES (?, ?, ?, ?, 1, ?, ?, ?)
                ON CONFLICT(spool_id) DO UPDATE SET
                    attempts = attempts + 1,
                    next_attempt = excluded.next_attempt,
                    last_error = excluded.last_error
                """,
                (
                    spool_id,
                    topic,
                    payload,
                    received_ns,
                    time.time() + progressive_delay,
                    error[:1000],
                    time.time(),
                ),
            )

    def claim_pending(self, limit: int, claim_seconds: float) -> list[PendingMessage]:
        now = time.time()
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                """
                SELECT spool_id, topic, payload, received_ns
                FROM pending_message
                WHERE next_attempt <= ?
                ORDER BY created_at
                LIMIT ?
                """,
                (now, limit),
            ).fetchall()
            if rows:
                connection.executemany(
                    "UPDATE pending_message SET next_attempt = ? WHERE spool_id = ?",
                    [(now + claim_seconds, row[0]) for row in rows],
                )
        return [PendingMessage(*row) for row in rows]

    def release_pending(self, spool_id: str, delay_seconds: float) -> None:
        with self._lock, self._connect() as connection:
            connection.execute(
                "UPDATE pending_message SET next_attempt = ? WHERE spool_id = ?",
                (time.time() + delay_seconds, spool_id),
            )

    def delete_pending(self, *spool_ids: str | None) -> None:
        ids = [value for value in spool_ids if value]
        if not ids:
            return
        with self._lock, self._connect() as connection:
            connection.executemany(
                "DELETE FROM pending_message WHERE spool_id = ?",
                [(value,) for value in set(ids)],
            )

    def pending_count(self) -> int:
        with self._connect() as connection:
            return int(connection.execute("SELECT count(*) FROM pending_message").fetchone()[0])

    def is_processed(self, message_id: str) -> bool:
        with self._connect() as connection:
            return connection.execute(
                "SELECT 1 FROM processed_message WHERE message_id = ?", (message_id,)
            ).fetchone() is not None

    def mark_processed(self, message_id: str) -> None:
        with self._lock, self._connect() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO processed_message(message_id, processed_at) VALUES (?, ?)",
                (message_id, time.time()),
            )

    def validate_field_types(
        self, measurement: str, field_types: dict[str, str]
    ) -> list[str]:
        incompatible: list[str] = []
        with self._lock, self._connect() as connection:
            for variable, value_type in field_types.items():
                row = connection.execute(
                    "SELECT value_type FROM field_type WHERE measurement = ? AND variable = ?",
                    (measurement, variable),
                ).fetchone()
                if row is not None and row[0] != value_type:
                    incompatible.append(f"{variable}: esperado {row[0]}, recibido {value_type}")
                elif row is None:
                    connection.execute(
                        "INSERT INTO field_type(measurement, variable, value_type) VALUES (?, ?, ?)",
                        (measurement, variable, value_type),
                    )
        return incompatible
