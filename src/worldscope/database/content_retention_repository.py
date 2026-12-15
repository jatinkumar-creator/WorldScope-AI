
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from worldscope.ingestion.retention_models import (
    ContentRetentionPermission,
)

DEFAULT_DATABASE_PATH = (
    Path(__file__).resolve().parents[3]
    / "data"
    / "worldscope.db"
)


class ContentRetentionPermissionRepository:
    """Stores content-retention permission records and their history."""

    def __init__(
        self,
        database_path: str | Path = DEFAULT_DATABASE_PATH,
    ):
        self.database_path = Path(database_path)

        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.initialize_database()

    def _connect(self) -> sqlite3.Connection:
        """Create a connection to the SQLite database."""

        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row

        return connection

    def initialize_database(self) -> None:
        """Create the permission history table and indexes."""

        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS content_retention_permissions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_id TEXT NOT NULL,
                    content_type TEXT NOT NULL,
                    permission_status TEXT NOT NULL,
                    evidence_reference TEXT,
                    reviewed_by TEXT,
                    reviewed_at_utc TEXT,
                    expires_at_utc TEXT,
                    notes TEXT,
                    recorded_at_utc TEXT NOT NULL
                )
                """
            )

            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS
                idx_retention_permissions_source_type
                ON content_retention_permissions (
                    source_id,
                    content_type,
                    id
                )
                """
            )

    def save_permission(
        self,
        permission: ContentRetentionPermission,
    ) -> int:
        """
        Append a permission record without modifying earlier records.

        Returns the generated database ID.
        """

        if not isinstance(
            permission,
            ContentRetentionPermission,
        ):
            raise TypeError(
                "permission must be a ContentRetentionPermission."
            )

        recorded_at = datetime.now(UTC).isoformat()

        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO content_retention_permissions (
                    source_id,
                    content_type,
                    permission_status,
                    evidence_reference,
                    reviewed_by,
                    reviewed_at_utc,
                    expires_at_utc,
                    notes,
                    recorded_at_utc
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    permission.source_id,
                    permission.content_type,
                    permission.permission_status,
                    permission.evidence_reference,
                    permission.reviewed_by,
                    (
                        permission.reviewed_at_utc.isoformat()
                        if permission.reviewed_at_utc
                        else None
                    ),
                    (
                        permission.expires_at_utc.isoformat()
                        if permission.expires_at_utc
                        else None
                    ),
                    permission.notes,
                    recorded_at,
                ),
            )

            return cursor.lastrowid

    def get_latest_permission(
        self,
        source_id: str,
        content_type: str,
    ) -> ContentRetentionPermission | None:
        """Retrieve the latest recorded permission for a content type."""

        self._validate_lookup(source_id, content_type)

        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT *
                FROM content_retention_permissions
                WHERE source_id = ?
                AND content_type = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (source_id.strip(), content_type),
            ).fetchone()

        if row is None:
            return None

        return self._row_to_permission(row)

    def get_permission_history(
        self,
        source_id: str,
        content_type: str,
    ) -> list[ContentRetentionPermission]:
        """Retrieve all permission records, newest first."""

        self._validate_lookup(source_id, content_type)

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM content_retention_permissions
                WHERE source_id = ?
                AND content_type = ?
                ORDER BY id DESC
                """,
                (source_id.strip(), content_type),
            ).fetchall()

        return [
            self._row_to_permission(row)
            for row in rows
        ]

    def is_retention_allowed(
        self,
        source_id: str,
        content_type: str,
        timestamp: datetime | None = None,
    ) -> bool:
        """
        Check whether the latest permission allows retention.

        Missing, pending, rejected, or expired permissions are denied.
        """

        permission = self.get_latest_permission(
            source_id,
            content_type,
        )

        if permission is None:
            return False

        validation_time = timestamp or datetime.now(UTC)

        return permission.is_valid_at(validation_time)

    @staticmethod
    def _validate_lookup(
        source_id: str,
        content_type: str,
    ) -> None:
        """Validate permission lookup parameters."""

        if not isinstance(source_id, str) or not source_id.strip():
            raise ValueError("Source ID cannot be empty.")

        if not isinstance(content_type, str):
            raise TypeError("Content type must be a string.")

        if content_type not in {"metadata", "excerpt", "full_text"}:
            raise ValueError("Unsupported content type.")

    @staticmethod
    def _row_to_permission(
        row: sqlite3.Row,
    ) -> ContentRetentionPermission:
        """Convert a database row into a permission model."""

        return ContentRetentionPermission(
            source_id=row["source_id"],
            content_type=row["content_type"],
            permission_status=row["permission_status"],
            evidence_reference=row["evidence_reference"],
            reviewed_by=row["reviewed_by"],
            reviewed_at_utc=(
                datetime.fromisoformat(row["reviewed_at_utc"])
                if row["reviewed_at_utc"]
                else None
            ),
            expires_at_utc=(
                datetime.fromisoformat(row["expires_at_utc"])
                if row["expires_at_utc"]
                else None
            ),
            notes=row["notes"],
        )
