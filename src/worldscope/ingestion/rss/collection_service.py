
from worldscope.ingestion.access_policy import SourcePolicyValidator
from worldscope.ingestion.rss.feed_fetcher import (
    FeedFetchError,
    SecureRSSFeedFetcher,
)
from worldscope.ingestion.rss.feed_registry import RSSFeedRegistry
from worldscope.ingestion.rss.models import RSSArticle, RSSFeed
from worldscope.ingestion.source_registry import SourceRegistry


class FeedCollectionError(Exception):
    """Raised when an RSS feed cannot be collected."""


class CollectionPolicyError(FeedCollectionError):
    """Raised when a publisher fails collection policy checks."""


class RSSCollectionService:
    """Coordinates policy validation and secure RSS feed collection."""

    def __init__(
        self,
        feed_registry: RSSFeedRegistry,
        source_registry: SourceRegistry,
        policy_validator: SourcePolicyValidator,
        fetcher: SecureRSSFeedFetcher,
    ):
        if not isinstance(feed_registry, RSSFeedRegistry):
            raise TypeError("feed_registry must be an RSSFeedRegistry.")

        if not isinstance(source_registry, SourceRegistry):
            raise TypeError("source_registry must be a SourceRegistry.")

        if not isinstance(policy_validator, SourcePolicyValidator):
            raise TypeError(
                "policy_validator must be a SourcePolicyValidator."
            )

        if not isinstance(fetcher, SecureRSSFeedFetcher):
            raise TypeError(
                "fetcher must be a SecureRSSFeedFetcher."
            )

        self.feed_registry = feed_registry
        self.source_registry = source_registry
        self.policy_validator = policy_validator
        self.fetcher = fetcher

    def collect_feed(self, feed_id: str) -> list[RSSArticle]:
        """Collect articles from one registered and approved RSS feed."""

        if not isinstance(feed_id, str) or not feed_id.strip():
            raise ValueError("Feed ID cannot be empty.")

        # Step 1: Retrieve the registered feed.
        feed: RSSFeed = self.feed_registry.get_feed(feed_id.strip())

        # Step 2: Reject disabled feeds before any network request.
        if not feed.enabled:
            raise FeedCollectionError("The RSS feed is disabled.")

        # Step 3: Retrieve the publisher associated with the feed.
        source = self.source_registry.get_source(feed.source_id)

        # Step 4: Validate the publisher's collection permissions.
        decision = self.policy_validator.validate(source)

        if not decision.allowed:
            raise CollectionPolicyError(decision.reason)

        # Step 5: Fetch and parse the feed using the secure fetcher.
        try:
            articles = self.fetcher.fetch_articles(feed)
        except FeedFetchError as error:
            raise FeedCollectionError(
                f"Unable to collect feed '{feed_id}': {error}"
            ) from error

        # Step 6: Return structured article metadata.
        return articles
