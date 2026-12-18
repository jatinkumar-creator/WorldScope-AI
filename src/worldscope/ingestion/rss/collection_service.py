from datetime import UTC, datetime

from worldscope.database.article_models import StoredArticle
from worldscope.database.article_repository import ArticleRepository
from worldscope.database.content_retention_repository import (
    ContentRetentionPermissionRepository,
)
from worldscope.ingestion.access_policy import SourcePolicyValidator
from worldscope.ingestion.robots_checker import RobotsChecker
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
        retention_repository: (
            ContentRetentionPermissionRepository | None
        ) = None,
        robots_checker: RobotsChecker | None = None,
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

        if retention_repository is not None and not isinstance(
            retention_repository,
            ContentRetentionPermissionRepository,
        ):
            raise TypeError(
                "retention_repository must be a "
                "ContentRetentionPermissionRepository or None."
            )

        if robots_checker is not None and not isinstance(
            robots_checker,
            RobotsChecker,
        ):
            raise TypeError(
                "robots_checker must be a RobotsChecker or None."
            )

        if (
            article_repository is not None
            and retention_repository is None
        ):
            raise ValueError(
                "A retention repository is required when "
                "article persistence is enabled."
            )

        self.feed_registry = feed_registry
        self.source_registry = source_registry
        self.policy_validator = policy_validator
        self.fetcher = fetcher
        self.robots_checker = robots_checker

        self.deduplicator = (
            deduplicator
            if deduplicator is not None
            else ArticleDeduplicator()
        )

        self.article_repository = article_repository
        self.retention_repository = retention_repository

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

        # Step 5: Check actual robots.txt authorization.
        if source.robots_check_required:
            if self.robots_checker is None:
                raise CollectionPolicyError(
                    "Robots checking is required for this source, "
                    "but no RobotsChecker is configured."
                )

            robots_decision = self.robots_checker.check(
                source.base_url,
                feed.feed_url,
                source.source_id,
            )

            if not robots_decision.allowed:
                raise CollectionPolicyError(
                    "robots.txt policy denied RSS collection: "
                    f"{robots_decision.reason}"
                )

        # Step 6: Fetch and parse RSS articles securely.
        try:
            articles = self.fetcher.fetch_articles(feed)
        except FeedFetchError as error:
            raise FeedCollectionError(
                f"Unable to collect feed '{feed_id}': {error}"
            ) from error

        # Step 7: Check retention permissions before updating
        # shared deduplication state.
        persistence_enabled = (
            self.article_repository is not None
            and self.retention_repository is not None
        )

        collection_time = datetime.now(UTC)

        metadata_allowed = (
            not persistence_enabled
            or self.retention_repository.is_retention_allowed(
                source.source_id,
                "metadata",
                collection_time,
            )
        )

        excerpt_allowed = (
            persistence_enabled
            and source.store_excerpt
            and self.retention_repository.is_retention_allowed(
                source.source_id,
                "excerpt",
                collection_time,
            )
        )

        # Step 8: Deduplicate without poisoning shared state when
        # metadata persistence is not permitted.
        unique_articles = []
        response_seen_urls = set()

        for article in articles:
            normalized_url = self.deduplicator.normalize_url(
                article.article_url
            )

            # Remove duplicates within this feed response.
            if normalized_url in response_seen_urls:
                continue

            response_seen_urls.add(normalized_url)

            # Only update shared deduplication state when persistence
            # is disabled or metadata retention is permitted.
            if (
                (not persistence_enabled or metadata_allowed)
                and self.deduplicator.is_duplicate(article.article_url)
            ):
                continue

            unique_articles.append(article)

        # Step 9: Persist only independently authorized content.
        if persistence_enabled and metadata_allowed:
            for article in unique_articles:
                permitted_summary = (
                    article.summary if excerpt_allowed else None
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
                    collected_at_utc=collection_time,
                )

                self.article_repository.save_article_if_new(
                    stored_article
                )

        # Step 10: Return unique RSS articles.
        return unique_articles
