
from dataclasses import dataclass, field
from urllib.parse import urlparse

ALLOWED_METHODS = {
    "rss",
    "api",
    "scrapy",
    "httpx",
    "playwright",
}

ALLOWED_SCHEDULE_MODES = {
    "adaptive",
    "fixed",
}

ALLOWED_RETENTION_MODES = {
    "metadata_only",
    "permitted_excerpt",
    "full_text_permitted",
}

ALLOWED_PERMISSION_STATUSES = {
    "pending_review",
    "approved",
    "rejected",
}

ALLOWED_REVIEW_STATUSES = {
    "pending_review",
    "approved",
    "rejected",
}


@dataclass
class NewsSource:
    """Represents a registered news source."""

    source_id: str
    name: str
    base_url: str
    country: str
    languages: list[str]

    collection_method: str = "rss"
    enabled: bool = False

    schedule_mode: str = "adaptive"
    minimum_interval_seconds: int = 900
    maximum_interval_seconds: int = 21600

    retention_mode: str = "metadata_only"
    store_excerpt: bool = False
    store_full_text: bool = False

    permission_status: str = "pending_review"

    robots_check_required: bool = True
    terms_review_required: bool = True

    robots_review_status: str = "pending_review"
    terms_review_status: str = "pending_review"

    tags: list[str] = field(default_factory=list)

    def __post_init__(self):
        """Validate the source configuration."""

        self.source_id = self.source_id.strip()
        self.name = self.name.strip()
        self.base_url = self.base_url.strip()
        self.country = self.country.strip()

        if not self.source_id:
            raise ValueError("Source ID cannot be empty.")

        if not self.name:
            raise ValueError("Source name cannot be empty.")

        parsed_url = urlparse(self.base_url)

        if (
            parsed_url.scheme not in {"http", "https"}
            or not parsed_url.netloc
        ):
            raise ValueError("A valid HTTP or HTTPS URL is required.")

        if not self.country:
            raise ValueError("Country cannot be empty.")

        if not self.languages:
            raise ValueError("At least one language is required.")

        self.languages = [
            language.strip().lower()
            for language in self.languages
            if language.strip()
        ]

        if not self.languages:
            raise ValueError("At least one valid language is required.")

        if self.collection_method not in ALLOWED_METHODS:
            raise ValueError("Unsupported collection method.")

        if self.schedule_mode not in ALLOWED_SCHEDULE_MODES:
            raise ValueError("Unsupported scheduling mode.")

        if self.retention_mode not in ALLOWED_RETENTION_MODES:
            raise ValueError("Unsupported retention mode.")

        if self.permission_status not in ALLOWED_PERMISSION_STATUSES:
            raise ValueError("Invalid permission status.")

        if self.robots_review_status not in ALLOWED_REVIEW_STATUSES:
            raise ValueError("Invalid robots review status.")

        if self.terms_review_status not in ALLOWED_REVIEW_STATUSES:
            raise ValueError("Invalid terms of service review status.")

        if not isinstance(self.store_excerpt, bool):
            raise TypeError("store_excerpt must be a boolean.")

        if not isinstance(self.store_full_text, bool):
            raise TypeError("store_full_text must be a boolean.")

        # Excerpt retention requires explicit permission.
        if self.store_excerpt:
            if self.retention_mode != "permitted_excerpt":
                raise ValueError(
                    "Excerpt storage requires permitted_excerpt mode."
                )

            if self.permission_status != "approved":
                raise ValueError(
                    "Excerpt storage requires approved permission."
                )

        if self.minimum_interval_seconds <= 0:
            raise ValueError("Minimum interval must be positive.")

        if self.maximum_interval_seconds < self.minimum_interval_seconds:
            raise ValueError(
                "Maximum interval cannot be smaller than minimum interval."
            )

        # Full-text retention requires explicit permission.
        if self.store_full_text:
            if self.retention_mode != "full_text_permitted":
                raise ValueError(
                    "Full-text storage requires full_text_permitted mode."
                )

            if self.permission_status != "approved":
                raise ValueError(
                    "Full-text storage requires approved permission."
                )

        if self.enabled and self.permission_status != "approved":
            raise ValueError(
                "A source must have approved permission before activation."
            )
