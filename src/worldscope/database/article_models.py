
from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(frozen=True)
class StoredArticle:
    """Represents article content prepared for database storage."""

    source_id: str
    title: str
    article_url: str
    normalized_url: str

    published_at_utc: datetime | None = None
    author: str | None = None
    summary: str | None = None
    full_text: str | None = None
    collected_at_utc: datetime | None = None
    id: int | None = None

    def __post_init__(self):
        """Validate article metadata and content before storage."""

        required_fields = {
            "source_id": self.source_id,
            "title": self.title,
            "article_url": self.article_url,
            "normalized_url": self.normalized_url,
        }

        for field_name, value in required_fields.items():
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name} cannot be empty.")

        if self.author is not None and not isinstance(self.author, str):
            raise TypeError("Author must be a string or None.")

        if self.summary is not None and not isinstance(self.summary, str):
            raise TypeError("Summary must be a string or None.")

        if self.full_text is not None and not isinstance(
            self.full_text, str
        ):
            raise TypeError("Full text must be a string or None.")

        if self.id is not None:
            if not isinstance(self.id, int) or isinstance(self.id, bool):
                raise TypeError("Article ID must be an integer or None.")

            if self.id <= 0:
                raise ValueError("Article ID must be positive.")

        self._validate_timestamp(
            "published_at_utc",
            self.published_at_utc,
        )

        self._validate_timestamp(
            "collected_at_utc",
            self.collected_at_utc,
        )

        if self.collected_at_utc is not None:
            object.__setattr__(
                self,
                "collected_at_utc",
                self.collected_at_utc.astimezone(UTC),
            )

        if self.published_at_utc is not None:
            object.__setattr__(
                self,
                "published_at_utc",
                self.published_at_utc.astimezone(UTC),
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
