
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class RSSFeed:
    """Represents a registered RSS or Atom feed."""

    source_id: str
    feed_url: str
    enabled: bool = True

    def __post_init__(self):
        if not isinstance(self.source_id, str) or not self.source_id.strip():
            raise ValueError("Source ID cannot be empty.")

        if not isinstance(self.feed_url, str) or not self.feed_url.strip():
            raise ValueError("Feed URL cannot be empty.")

        if not isinstance(self.enabled, bool):
            raise TypeError("Enabled must be a boolean.")


@dataclass(frozen=True)
class RSSArticle:
    """Represents news article metadata extracted from a feed."""

    source_id: str
    title: str
    article_url: str
    published_at: datetime | None = None
    author: str | None = None
    summary: str | None = None

    def __post_init__(self):
        if not isinstance(self.source_id, str) or not self.source_id.strip():
            raise ValueError("Source ID cannot be empty.")

        if not isinstance(self.title, str) or not self.title.strip():
            raise ValueError("Article title cannot be empty.")

        if not isinstance(self.article_url, str) or not self.article_url.strip():
            raise ValueError("Article URL cannot be empty.")

        if (
            self.published_at is not None
            and not isinstance(self.published_at, datetime)
        ):
            raise ValueError("Published date must be a datetime or None.")

        if self.author is not None and not isinstance(self.author, str):
            raise ValueError("Author must be a string or None.")

        if self.summary is not None and not isinstance(self.summary, str):
            raise ValueError("Summary must be a string or None.")
