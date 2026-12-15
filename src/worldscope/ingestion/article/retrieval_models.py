from dataclasses import dataclass
from datetime import UTC, datetime

RETRIEVAL_STATUSES = {
    "retrieved",
    "source_rejected",
    "retention_denied",
    "robots_disallowed",
    "fetch_failed",
    "response_rejected",
    "unsupported_content",
    "extraction_failed",
    "persistence_failed",
}


@dataclass(frozen=True)
class ArticleRetrievalResult:
    """Represents the outcome of an article retrieval attempt."""

    source_id: str
    article_url: str
    status: str
    reason: str

    final_url: str | None = None
    content_type: str | None = None
    retrieved_at_utc: datetime | None = None

    def __post_init__(self):
        """Validate the retrieval result."""

        required_fields = {
            "source_id": self.source_id,
            "article_url": self.article_url,
            "status": self.status,
            "reason": self.reason,
        }

        for field_name, value in required_fields.items():
            if not isinstance(value, str):
                raise TypeError(f"{field_name} must be a string.")

            if not value.strip():
                raise ValueError(f"{field_name} cannot be empty.")

        if self.status not in RETRIEVAL_STATUSES:
            raise ValueError("Unsupported retrieval status.")

        if self.final_url is not None:
            if not isinstance(self.final_url, str):
                raise TypeError("final_url must be a string or None.")

            if not self.final_url.strip():
                raise ValueError("final_url cannot be empty.")

        if self.content_type is not None:
            if not isinstance(self.content_type, str):
                raise TypeError("content_type must be a string or None.")

            if not self.content_type.strip():
                raise ValueError("content_type cannot be empty.")

        if self.retrieved_at_utc is not None:
            if not isinstance(self.retrieved_at_utc, datetime):
                raise TypeError("retrieved_at_utc must be a datetime or None.")

            if (
                self.retrieved_at_utc.tzinfo is None
                or self.retrieved_at_utc.utcoffset() is None
            ):
                raise ValueError("retrieved_at_utc must be timezone-aware.")

            object.__setattr__(
                self,
                "retrieved_at_utc",
                self.retrieved_at_utc.astimezone(UTC),
            )
