
from datetime import UTC, datetime

from worldscope.database.article_models import StoredArticle
from worldscope.database.article_repository import ArticleRepository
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
    """Coordinates RSS collection, deduplication, and persistence."""

    def __init__(
        self,
        feed_registry: RSSFeedRegistry,
        source_registry: SourceRegistry,
        policy_validator: SourcePolicyValidator,
        fetcher: SecureRSSFeedFetcher,
        deduplicator: ArticleDeduplicator | None = None,
        article_repository: ArticleRepository | None = None,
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

        if article_repository is not None and not isinstance(
            article_repository,
            ArticleRepository,
        ):
            raise TypeError(
                "article_repository must be an ArticleRepository or None."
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

        self.article_repository = article_repository

    def collect_feed(self, feed_id: str) -> list[RSSArticle]:
        """Collect, deduplicate, and optionally persist RSS articles."""

        if not isinstance(feed_id, str) or not feed_id.strip():
            raise ValueError("Feed ID cannot be empty.")

        # Step 1: Retrieve the registered feed.
        feed: RSSFeed = self.feed_registry.get_feed(feed_id.strip())

        # Step 2: Reject disabled feeds.
        if not feed.enabled:
            raise FeedCollectionError("The RSS feed is disabled.")

        # Step 3: Retrieve the publisher.
        source = self.source_registry.get_source(feed.source_id)

        # Step 4: Validate publisher collection permissions.
        decision = self.policy_validator.validate(source)

        if not decision.allowed:
            raise CollectionPolicyError(decision.reason)

        # Step 5: Fetch and parse RSS articles securely.
        try:
            articles = self.fetcher.fetch_articles(feed)
        except FeedFetchError as error:
            raise FeedCollectionError(
                f"Unable to collect feed '{feed_id}': {error}"
            ) from error

        # Step 6: Filter duplicate article URLs.
        unique_articles = []

        for article in articles:
            if self.deduplicator.is_duplicate(article.article_url):
                continue

            unique_articles.append(article)

        # Step 7: Persist articles when a repository is configured.
        if self.article_repository is not None:
            for article in unique_articles:

                # Store RSS summaries only with explicit excerpt permission.
                permitted_summary = (
                    article.summary if source.store_excerpt else None
                )

                stored_article = StoredArticle(
                    source_id=article.source_id,
                    title=article.title,
                    article_url=article.article_url,
                    normalized_url=self.deduplicator.normalize_url(
                        article.article_url
                    ),
                    published_at_utc=article.published_at,
                    author=article.author,
                    summary=permitted_summary,
                    collected_at_utc=datetime.now(UTC),
                )

                self.article_repository.save_article_if_new(
                    stored_article
                )

        # Step 8: Return unique RSS articles.
        return unique_articles
