
from dataclasses import dataclass
from datetime import UTC, datetime

ALLOWED_ROBOTS_REVIEW_STATUSES = {
    "pending_review",
    "approved",
    "rejected",
}


@dataclass(frozen=True)
class RobotsAuditRecord:
    """Stores an auditable robots.txt check result."""

    source_id: str
    robots_url: str
    checked_at_utc: datetime
    http_status: int | None
    content_sha256: str | None
    review_status: str = "pending_review"

    def __post_init__(self):
        """Validate the audit record."""

        if not self.source_id.strip():
            raise ValueError("Source ID cannot be empty.")

        if not self.robots_url.strip():
            raise ValueError("Robots URL cannot be empty.")

        if (
            self.checked_at_utc.tzinfo is None
            or self.checked_at_utc.utcoffset() is None
        ):
            raise ValueError("Check timestamp must be timezone-aware.")

        if self.checked_at_utc.utcoffset().total_seconds() != 0:
            raise ValueError("Check timestamp must use UTC.")

        if self.http_status is not None and (
            not isinstance(self.http_status, int)
            or isinstance(self.http_status, bool)
            or not 100 <= self.http_status <= 599
        ):
            raise ValueError("Invalid HTTP status code.")

        if self.content_sha256 is not None:
            if len(self.content_sha256) != 64:
                raise ValueError("SHA-256 hash must contain 64 characters.")

            try:
                int(self.content_sha256, 16)
            except ValueError as error:
                raise ValueError(
                    "SHA-256 hash must contain hexadecimal characters."
                ) from error

        if self.review_status not in ALLOWED_ROBOTS_REVIEW_STATUSES:
            raise ValueError("Invalid robots review status.")


def create_audit_timestamp() -> datetime:
    """Return the current timezone-aware UTC timestamp."""

    return datetime.now(UTC)
