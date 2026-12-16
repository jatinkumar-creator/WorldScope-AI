
from dataclasses import dataclass
from urllib.parse import urlsplit

from worldscope.ingestion.secure_http.url_validator import (
    validate_feed_url,
)


@dataclass(frozen=True)
class APIFieldMapping:
    """Maps JSON record fields to the existing RSSArticle model."""

    title: str
    article_url: str
    published_at: str | None = None
    author: str | None = None
    summary: str | None = None

    def __post_init__(self) -> None:
        required_fields = {
            "title": self.title,
            "article_url": self.article_url,
        }

        for field_name, value in required_fields.items():
            if not isinstance(value, str) or not value.strip():
                raise ValueError(
                    f"{field_name} mapping cannot be empty."
                )

        optional_fields = {
            "published_at": self.published_at,
            "author": self.author,
            "summary": self.summary,
        }

        for field_name, value in optional_fields.items():
            if value is not None and (
                not isinstance(value, str) or not value.strip()
            ):
                raise ValueError(
                    f"{field_name} mapping must be a non-empty string."
                )


@dataclass(frozen=True)
class APIEndpoint:
    """Represents a configured public JSON API endpoint."""

    endpoint_id: str
    source_id: str
    endpoint_url: str
    records_path: str
    fields: APIFieldMapping
    enabled: bool = False

    def __post_init__(self) -> None:
        for field_name in ("endpoint_id", "source_id", "records_path"):
            value = getattr(self, field_name)

            if not isinstance(value, str) or not value.strip():
                raise ValueError(
                    f"{field_name} cannot be empty."
                )

        if not isinstance(self.enabled, bool):
            raise TypeError("enabled must be a boolean.")

        if not isinstance(self.fields, APIFieldMapping):
            raise TypeError(
                "fields must be an APIFieldMapping instance."
            )

        validated_url = validate_feed_url(self.endpoint_url)
        object.__setattr__(self, "endpoint_url", validated_url)

        parsed_url = urlsplit(validated_url)

        if parsed_url.query or parsed_url.fragment:
            raise ValueError(
                "API endpoint URL cannot contain a query or fragment."
            )
