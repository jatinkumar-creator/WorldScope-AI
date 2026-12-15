
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urlsplit

MIME_TYPE_PATTERN = re.compile(
    r"^[A-Za-z0-9!#$&^_.+-]+/[A-Za-z0-9!#$&^_.+-]+$"
)


def validate_http_url(value: str, field_name: str) -> None:
    """Validate an absolute HTTP or HTTPS URL."""

    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError as error:
        raise ValueError(f"{field_name} is invalid.") from error

    if (
        parsed.scheme.lower() not in ("http", "https")
        or not hostname
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise ValueError(
            f"{field_name} must be a valid HTTP or HTTPS URL."
        )

    if port is not None and not 1 <= port <= 65535:
        raise ValueError(f"{field_name} contains an invalid port.")


@dataclass(frozen=True)
class RetrievedArticleContent:
    """Represents content extracted from a publisher's article page."""

    source_id: str
    article_url: str
    final_url: str
    title: str
    content: str
    content_type: str
    retrieved_at_utc: datetime

    def __post_init__(self):
        """Validate article content before it enters the retrieval pipeline."""

        required_fields = {
            "source_id": self.source_id,
            "article_url": self.article_url,
            "final_url": self.final_url,
            "title": self.title,
            "content": self.content,
            "content_type": self.content_type,
        }

        for field_name, value in required_fields.items():
            if not isinstance(value, str):
                raise TypeError(f"{field_name} must be a string.")

            if not value.strip():
                raise ValueError(f"{field_name} cannot be empty.")

        validate_http_url(self.article_url, "article_url")
        validate_http_url(self.final_url, "final_url")

        if not MIME_TYPE_PATTERN.fullmatch(self.content_type):
            raise ValueError("content_type must be a valid MIME type.")

        if not isinstance(self.retrieved_at_utc, datetime):
            raise TypeError(
                "retrieved_at_utc must be a datetime instance."
            )

        if (
            self.retrieved_at_utc.tzinfo is None
            or self.retrieved_at_utc.utcoffset() is None
        ):
            raise ValueError(
                "retrieved_at_utc must be timezone-aware."
            )

        object.__setattr__(
            self,
            "retrieved_at_utc",
            self.retrieved_at_utc.astimezone(UTC),
        )
