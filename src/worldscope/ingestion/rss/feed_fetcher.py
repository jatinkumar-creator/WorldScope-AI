
from datetime import UTC, datetime
from http.client import HTTPException
from time import struct_time
from urllib.parse import urljoin, urlsplit

import feedparser

from worldscope.ingestion.rss.models import RSSArticle, RSSFeed
from worldscope.ingestion.rss.url_validator import validate_feed_url
from worldscope.ingestion.secure_http.connection import (
    SecureHTTPConfig,
    create_pinned_connection,
)

REDIRECT_STATUS_CODES = {301, 302, 303, 307, 308}
READ_CHUNK_SIZE = 64 * 1024


class FeedFetchError(Exception):
    """Raised when a secure RSS feed request cannot be completed."""


class SecureRSSFeedFetcher:
    """Fetches and parses RSS/Atom feeds using pinned HTTP connections."""

    def __init__(self, config: SecureHTTPConfig | None = None):
        self.config = config or SecureHTTPConfig()

    def _read_bounded_response(self, response) -> bytes:
        """Read an HTTP response incrementally within the configured size limit."""

        chunks = []
        total_bytes = 0

        while total_bytes <= self.config.max_response_bytes:
            remaining_bytes = (
                self.config.max_response_bytes - total_bytes
            )

            bytes_to_read = min(
                READ_CHUNK_SIZE,
                remaining_bytes + 1,
            )

            chunk = response.read(bytes_to_read)

            if not chunk:
                break

            if not isinstance(chunk, bytes):
                raise FeedFetchError(
                    "Feed response returned invalid content."
                )

            chunks.append(chunk)
            total_bytes += len(chunk)

            if total_bytes > self.config.max_response_bytes:
                raise FeedFetchError(
                    "Feed response exceeds the maximum allowed size."
                )

        return b"".join(chunks)

    def fetch_content(self, feed_url: str) -> bytes:
        """Fetch feed content while enforcing network and size restrictions."""

        current_url = validate_feed_url(feed_url)
        redirects_followed = 0

        while True:
            connection = None
            response = None

            try:
                connection = create_pinned_connection(
                    current_url,
                    self.config,
                )

                # Establish the pinned connection using its connect timeout.
                connection.connect()

                # Apply the separate read timeout after connection setup.
                if connection.sock is not None:
                    connection.sock.settimeout(
                        self.config.read_timeout_seconds
                    )

                parsed_url = urlsplit(current_url)
                request_target = parsed_url.path or "/"

                if parsed_url.query:
                    request_target += f"?{parsed_url.query}"

                connection.request(
                    "GET",
                    request_target,
                    headers={
                        "User-Agent": self.config.user_agent,
                        "Accept": (
                            "application/rss+xml, "
                            "application/atom+xml, "
                            "application/xml, "
                            "text/xml, */*;q=0.1"
                        ),
                        "Accept-Encoding": "identity",
                    },
                )

                response = connection.getresponse()

                if response.status in REDIRECT_STATUS_CODES:
                    location = response.getheader("Location")

                    if not location:
                        raise FeedFetchError(
                            "Redirect response did not provide a Location."
                        )

                    if redirects_followed >= self.config.max_redirects:
                        raise FeedFetchError(
                            "Maximum redirect limit exceeded."
                        )

                    next_url = urljoin(current_url, location)

                    # Every redirect destination must pass URL validation.
                    current_url = validate_feed_url(next_url)
                    redirects_followed += 1
                    continue

                if not 200 <= response.status < 300:
                    raise FeedFetchError(
                        f"Feed server returned HTTP status {response.status}."
                    )

                content_length = response.getheader("Content-Length")

                if content_length is not None:
                    try:
                        declared_size = int(content_length)
                    except ValueError as error:
                        raise FeedFetchError(
                            "Server returned an invalid Content-Length."
                        ) from error

                    if declared_size < 0:
                        raise FeedFetchError(
                            "Server returned a negative Content-Length."
                        )

                    if declared_size > self.config.max_response_bytes:
                        raise FeedFetchError(
                            "Feed response exceeds the maximum allowed size."
                        )

                return self._read_bounded_response(response)

            except FeedFetchError:
                raise

            except (TimeoutError, OSError, HTTPException) as error:
                raise FeedFetchError(
                    f"Unable to securely fetch feed: {error}"
                ) from error

            finally:
                if response is not None:
                    response.close()

                if connection is not None:
                    connection.close()

    @staticmethod
    def _convert_published_date(
        published_value: struct_time | None,
    ) -> datetime | None:
        """Convert a parsed feed publication date into UTC."""

        if published_value is None:
            return None

        try:
            return datetime(
                *published_value[:6],
                tzinfo=UTC,
            )
        except (TypeError, ValueError, OverflowError):
            return None

    def parse_articles(
        self,
        content: bytes,
        source_id: str,
    ) -> list[RSSArticle]:
        """Convert RSS/Atom feed entries into RSSArticle objects."""

        if not isinstance(content, bytes):
            raise TypeError("Feed content must be bytes.")

        if not isinstance(source_id, str) or not source_id.strip():
            raise ValueError("Source ID cannot be empty.")

        parsed_feed = feedparser.parse(content)
        articles = []

        for entry in parsed_feed.entries:
            title = entry.get("title")
            article_url = entry.get("link")

            # Ignore entries without the minimum required metadata.
            if not isinstance(title, str) or not title.strip():
                continue

            if (
                not isinstance(article_url, str)
                or not article_url.strip()
            ):
                continue

            published_at = self._convert_published_date(
                entry.get("published_parsed")
                or entry.get("updated_parsed")
            )

            author = entry.get("author")
            summary = entry.get("summary")

            article = RSSArticle(
                source_id=source_id.strip(),
                title=title.strip(),
                article_url=article_url.strip(),
                published_at=published_at,
                author=author if isinstance(author, str) else None,
                summary=summary if isinstance(summary, str) else None,
            )

            articles.append(article)

        return articles

    def fetch_articles(self, feed: RSSFeed) -> list[RSSArticle]:
        """Fetch and parse articles from an enabled RSS/Atom feed."""

        if not isinstance(feed, RSSFeed):
            raise TypeError("feed must be an RSSFeed instance.")

        if not feed.enabled:
            raise FeedFetchError("The RSS feed is disabled.")

        content = self.fetch_content(feed.feed_url)

        return self.parse_articles(
            content=content,
            source_id=feed.source_id,
        )
