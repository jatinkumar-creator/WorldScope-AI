
import sqlite3
from pathlib import Path

from worldscope.ingestion.robots_audit import RobotsAuditRecord

DEFAULT_DATABASE_PATH = (
    Path(__file__).resolve().parents[3]
    / "data"
    / "worldscope.db"
)


class RobotsAuditRepository:
    """Stores and retrieves robots.txt audit records using SQLite."""

    def __init__(
        self,
        database_path: str | Path = DEFAULT_DATABASE_PATH,
    ):
        self.database_path = Path(database_path)

        # Create the database directory if it does not exist.
        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.initialize_database()

    def _connect(self):
        """Create a connection to the SQLite database."""

        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row

        return connection

    def initialize_database(self):
        """Create the robots audit table and index if necessary."""

        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS robots_audit_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_id TEXT NOT NULL,
                    robots_url TEXT NOT NULL,
                    checked_at_utc TEXT NOT NULL,
                    http_status INTEGER,
                    content_sha256 TEXT,
                    review_status TEXT NOT NULL DEFAULT 'pending_review'
                )
                """
            )

            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS
                idx_robots_audit_source_id
                ON robots_audit_records(source_id)
                """
            )

    def save_audit_record(
        self,
        record: RobotsAuditRecord,
    ) -> int:
        """Save a RobotsAuditRecord and return its database ID."""

        if not isinstance(record, RobotsAuditRecord):
            raise TypeError(
                "record must be a RobotsAuditRecord instance."
            )

        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO robots_audit_records (
                    source_id,
                    robots_url,
                    checked_at_utc,
                    http_status,
                    content_sha256,
                    review_status
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    record.source_id,
                    record.robots_url,
                    record.checked_at_utc.isoformat(),
                    record.http_status,
                    record.content_sha256,
                    record.review_status,
                ),
            )

            return cursor.lastrowid

    def get_audit_history(
        self,
        source_id: str,
    ) -> list[dict]:
        """Retrieve audit history for a news source."""

        if not isinstance(source_id, str) or not source_id.strip():
            raise ValueError("Source ID cannot be empty.")

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM robots_audit_records
                WHERE source_id = ?
                ORDER BY checked_at_utc DESC, id DESC
                """,
                (source_id.strip(),),
            ).fetchall()

            return [dict(row) for row in rows]
