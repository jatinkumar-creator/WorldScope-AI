
from worldscope.ingestion.rss.models import RSSFeed


class RSSFeedRegistry:
    """Manages registered RSS and Atom feeds."""

    def __init__(self):
        self._feeds: dict[str, RSSFeed] = {}

    def add_feed(self, feed: RSSFeed) -> None:
        """Register a single RSS feed."""

        if not isinstance(feed, RSSFeed):
            raise TypeError("feed must be an RSSFeed instance.")

        if not feed.feed_id.strip():
            raise ValueError("Feed ID cannot be empty.")

        if feed.feed_id in self._feeds:
            raise ValueError(
                f"Feed '{feed.feed_id}' already exists."
            )

        self._feeds[feed.feed_id] = feed

    def add_feeds(self, feeds: list[RSSFeed]) -> None:
        """Register multiple feeds atomically."""

        pending_feeds = {}

        for feed in feeds:
            if not isinstance(feed, RSSFeed):
                raise TypeError(
                    "Every item must be an RSSFeed instance."
                )

            feed_id = feed.feed_id

            if not feed_id.strip():
                raise ValueError("Feed ID cannot be empty.")

            if feed_id in self._feeds or feed_id in pending_feeds:
                raise ValueError(
                    f"Feed '{feed_id}' already exists."
                )

            pending_feeds[feed_id] = feed

        self._feeds.update(pending_feeds)

    def get_feed(self, feed_id: str) -> RSSFeed:
        """Retrieve a feed using its ID."""

        if not isinstance(feed_id, str) or not feed_id.strip():
            raise ValueError("Feed ID cannot be empty.")

        if feed_id not in self._feeds:
            raise KeyError(f"Feed '{feed_id}' was not found.")

        return self._feeds[feed_id]

    def list_feeds(self) -> list[RSSFeed]:
        """Return all registered feeds."""

        return list(self._feeds.values())

    def list_enabled_feeds(self) -> list[RSSFeed]:
        """Return only enabled feeds."""

        return [
            feed
            for feed in self._feeds.values()
            if feed.enabled
        ]

    def remove_feed(self, feed_id: str) -> None:
        """Remove a registered feed."""

        if not isinstance(feed_id, str) or not feed_id.strip():
            raise ValueError("Feed ID cannot be empty.")

        if feed_id not in self._feeds:
            raise KeyError(f"Feed '{feed_id}' was not found.")

        del self._feeds[feed_id]

    def count(self) -> int:
        """Return the number of registered feeds."""

        return len(self._feeds)
