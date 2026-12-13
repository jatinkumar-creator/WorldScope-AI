
from worldscope.ingestion.access_policy import SourcePolicyValidator
from worldscope.ingestion.rss.deduplication import ArticleDeduplicator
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
        deduplicator: ArticleDeduplicator | None = None,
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

        if deduplicator is not None and not isinstance(
            deduplicator,
            ArticleDeduplicator,
        ):
            raise TypeError(
                "deduplicator must be an ArticleDeduplicator or None."
            )

        self.feed_registry = feed_registry
        self.source_registry = source_registry
        self.policy_validator = policy_validator
        self.fetcher = fetcher
        self.deduplicator = (
            deduplicator
            if deduplicator is not None
            else ArticleDeduplicator()
        )

    def collect_feed(self, feed_id: str) -> list[RSSArticle]:
        """Collect unique articles from a registered and approved RSS feed."""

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

        # Step 6: Remove articles whose normalized URLs were already seen.
        unique_articles = [
            article
            for article in articles
            if not self.deduplicator.is_duplicate(article.article_url)
        ]

        # Step 7: Return only unique article metadata.
        return unique_articles
