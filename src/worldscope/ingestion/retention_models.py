
from dataclasses import dataclass
from datetime import UTC, datetime

ALLOWED_CONTENT_TYPES = {
    "metadata",
    "excerpt",
    "full_text",
}

ALLOWED_PERMISSION_STATUSES = {
    "pending_review",
    "approved",
    "rejected",
}


@dataclass(frozen=True)
class ContentRetentionPermission:
    """Represents a publisher's permission to retain a content type."""

    source_id: str
    content_type: str
    permission_status: str = "pending_review"

    evidence_reference: str | None = None
    reviewed_by: str | None = None
    reviewed_at_utc: datetime | None = None
    expires_at_utc: datetime | None = None
    notes: str | None = None

    def __post_init__(self):
        """Validate the retention permission record."""

        if not isinstance(self.source_id, str) or not self.source_id.strip():
            raise ValueError("Source ID cannot be empty.")

        if self.content_type not in ALLOWED_CONTENT_TYPES:
            raise ValueError("Unsupported content type.")

        if self.permission_status not in ALLOWED_PERMISSION_STATUSES:
            raise ValueError("Invalid permission status.")

        self._validate_optional_string(
            "evidence_reference",
            self.evidence_reference,
        )
        self._validate_optional_string("reviewed_by", self.reviewed_by)
        self._validate_optional_string("notes", self.notes)

        self._validate_timestamp(
            "reviewed_at_utc",
            self.reviewed_at_utc,
        )
        self._validate_timestamp(
            "expires_at_utc",
            self.expires_at_utc,
        )

        if self.permission_status == "approved":
            if not self.evidence_reference:
                raise ValueError(
                    "Approved permission requires an evidence reference."
                )

            if not self.reviewed_by:
                raise ValueError(
                    "Approved permission requires a reviewer."
                )

            if self.reviewed_at_utc is None:
                raise ValueError(
                    "Approved permission requires a review timestamp."
                )

        if (
            self.expires_at_utc is not None
            and self.reviewed_at_utc is not None
            and self.expires_at_utc <= self.reviewed_at_utc
        ):
            raise ValueError(
                "Permission expiry must be after the review timestamp."
            )

        if self.reviewed_at_utc is not None:
            object.__setattr__(
                self,
                "reviewed_at_utc",
                self.reviewed_at_utc.astimezone(UTC),
            )

        if self.expires_at_utc is not None:
            object.__setattr__(
                self,
                "expires_at_utc",
                self.expires_at_utc.astimezone(UTC),
            )

    @staticmethod
    def _validate_optional_string(
        field_name: str,
        value: str | None,
    ) -> None:
        """Validate optional string fields."""

        if value is not None and (
            not isinstance(value, str) or not value.strip()
        ):
            raise ValueError(
                f"{field_name} must be a non-empty string or None."
            )

    @staticmethod
    def _validate_timestamp(
        field_name: str,
        value: datetime | None,
    ) -> None:
        """Ensure timestamps are timezone-aware datetimes."""

        if value is None:
            return

        if not isinstance(value, datetime):
            raise TypeError(
                f"{field_name} must be a datetime or None."
            )

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(
                f"{field_name} must be timezone-aware."
            )

    def is_valid_at(self, timestamp: datetime) -> bool:
        """Check whether permission is approved and valid at a given time."""

        self._validate_timestamp("timestamp", timestamp)

        if timestamp is None:
            raise ValueError("A validation timestamp is required.")

        timestamp = timestamp.astimezone(UTC)

        if (
            self.permission_status != "approved"
            or self.reviewed_at_utc is None
            or timestamp < self.reviewed_at_utc
        ):
            return False

        return not (
            self.expires_at_utc is not None
            and timestamp >= self.expires_at_utc
        )
