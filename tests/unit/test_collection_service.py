
from unittest.mock import Mock

import pytest

from worldscope.database.article_repository import ArticleRepository
from worldscope.ingestion.access_policy import (
    PolicyDecision,
    SourcePolicyValidator,
)
from worldscope.ingestion.models import NewsSource
from worldscope.ingestion.rss.collection_service import (
    CollectionPolicyError,
    FeedCollectionError,
    RSSCollectionService,
)
from worldscope.ingestion.rss.feed_fetcher import (
    FeedFetchError,
    SecureRSSFeedFetcher,
)
from worldscope.ingestion.rss.feed_registry import RSSFeedRegistry
from worldscope.ingestion.rss.models import RSSArticle, RSSFeed
from worldscope.ingestion.source_registry import SourceRegistry


@pytest.fixture
def collection_setup():
    """Create a collection service with controlled dependencies."""

    feed_registry = RSSFeedRegistry()
    source_registry = SourceRegistry()

    policy_validator = SourcePolicyValidator()
    policy_validator.validate = Mock(
        return_value=PolicyDecision(
            allowed=True,
            reason="Source passed all access policy checks.",
        )
    )

    fetcher = SecureRSSFeedFetcher()
    fetcher.fetch_articles = Mock(return_value=[])

    feed = RSSFeed(
        source_id="example-news",
        feed_url="https://example.com/rss.xml",
        enabled=True,
        feed_id="example-feed",
    )

    feed_registry.add_feed(feed)

    source = NewsSource(
    source_id="example-news",
    name="Example News",
    base_url="https://example.com",
    country="IN",
    languages=["en"],
)

    source_registry.get_source = Mock(return_value=source)

    service = RSSCollectionService(
        feed_registry=feed_registry,
        source_registry=source_registry,
        policy_validator=policy_validator,
        fetcher=fetcher,
    )

    return {
        "service": service,
        "feed": feed,
        "feed_registry": feed_registry,
        "source_registry": source_registry,
        "policy_validator": policy_validator,
        "fetcher": fetcher,
    }


def test_collection_service_returns_articles(collection_setup):
    """Return articles produced by the secure fetcher."""

    expected_articles = [
        RSSArticle(
            source_id="example-news",
            title="Example news article",
            article_url="https://example.com/article",
        )
    ]

    collection_setup["fetcher"].fetch_articles.return_value = (
        expected_articles
    )

    articles = collection_setup["service"].collect_feed("example-feed")

    assert articles == expected_articles


def test_collection_service_retrieves_registered_feed(collection_setup):
    """Retrieve the requested feed from the feed registry."""

    service = collection_setup["service"]
    feed_registry = collection_setup["feed_registry"]

    service.collect_feed("example-feed")

    feed_registry.get_feed = Mock(
        wraps=feed_registry.get_feed
    )

    service.collect_feed("example-feed")

    feed_registry.get_feed.assert_called_with("example-feed")


def test_collection_service_rejects_empty_feed_id(collection_setup):
    """Reject an empty feed ID."""

    with pytest.raises(ValueError, match="Feed ID cannot be empty"):
        collection_setup["service"].collect_feed("")


def test_collection_service_rejects_non_string_feed_id(collection_setup):
    """Reject a feed ID that is not a string."""

    with pytest.raises(ValueError, match="Feed ID cannot be empty"):
        collection_setup["service"].collect_feed(None)


def test_collection_service_rejects_disabled_feed(collection_setup):
    """Do not collect a disabled feed."""

    disabled_feed = RSSFeed(
        source_id="example-news",
        feed_url="https://example.com/rss.xml",
        enabled=False,
        feed_id="disabled-feed",
    )

    collection_setup["feed_registry"].add_feed(disabled_feed)

    with pytest.raises(
        FeedCollectionError,
        match="RSS feed is disabled",
    ):
        collection_setup["service"].collect_feed("disabled-feed")

    collection_setup["source_registry"].get_source.assert_not_called()
    collection_setup["fetcher"].fetch_articles.assert_not_called()


def test_collection_service_retrieves_registered_source(collection_setup):
    """Retrieve the publisher associated with the feed."""

    service = collection_setup["service"]
    source_registry = collection_setup["source_registry"]

    service.collect_feed("example-feed")

    source_registry.get_source.assert_called_once_with("example-news")


def test_collection_service_validates_source_policy(collection_setup):
    """Validate publisher collection permissions."""

    service = collection_setup["service"]
    policy_validator = collection_setup["policy_validator"]

    service.collect_feed("example-feed")

    policy_validator.validate.assert_called_once()


def test_collection_service_rejects_denied_policy(collection_setup):
    """Do not fetch a feed when publisher policy validation fails."""

    collection_setup["policy_validator"].validate.return_value = (
        PolicyDecision(
            allowed=False,
            reason="Source permission is not approved.",
        )
    )

    with pytest.raises(
        CollectionPolicyError,
        match="Source permission is not approved",
    ):
        collection_setup["service"].collect_feed("example-feed")

    collection_setup["fetcher"].fetch_articles.assert_not_called()


def test_collection_service_fetches_feed_articles(collection_setup):
    """Pass the registered feed to the secure fetcher."""

    service = collection_setup["service"]
    fetcher = collection_setup["fetcher"]

    service.collect_feed("example-feed")

    fetcher.fetch_articles.assert_called_once_with(
        collection_setup["feed"]
    )


def test_collection_service_converts_fetch_error(collection_setup):
    """Convert FeedFetchError into FeedCollectionError."""

    collection_setup["fetcher"].fetch_articles.side_effect = (
        FeedFetchError("Network unavailable")
    )

    with pytest.raises(
        FeedCollectionError,
        match="Unable to collect feed",
    ):
        collection_setup["service"].collect_feed("example-feed")


def test_collection_service_preserves_fetch_error_as_cause(
    collection_setup,
):
    """Preserve the original fetch error as the exception cause."""

    collection_setup["fetcher"].fetch_articles.side_effect = (
        FeedFetchError("Network unavailable")
    )

    with pytest.raises(FeedCollectionError) as error:
        collection_setup["service"].collect_feed("example-feed")

    assert isinstance(error.value.__cause__, FeedFetchError)


def test_collection_service_returns_new_articles(collection_setup):
    """Return an article when its URL has not been seen before."""

    article = RSSArticle(
        source_id="example-news",
        title="First article",
        article_url="https://example.com/news/first",
    )

    collection_setup["fetcher"].fetch_articles.return_value = [article]

    articles = collection_setup["service"].collect_feed("example-feed")

    assert articles == [article]


def test_collection_service_filters_duplicate_articles(collection_setup):
    """Filter repeated article URLs from the same feed."""

    article = RSSArticle(
        source_id="example-news",
        title="First article",
        article_url="https://example.com/news/first",
    )

    collection_setup["fetcher"].fetch_articles.return_value = [
        article,
        article,
    ]

    articles = collection_setup["service"].collect_feed("example-feed")

    assert len(articles) == 1
    assert articles[0] == article


def test_collection_service_filters_normalized_duplicate_urls(
    collection_setup,
):
    """Treat tracking parameters and trailing slashes as duplicates."""

    first_article = RSSArticle(
        source_id="example-news",
        title="First version",
        article_url="https://example.com/news/story?utm_source=email",
    )

    second_article = RSSArticle(
        source_id="example-news",
        title="Second version",
        article_url="https://example.com/news/story/",
    )

    collection_setup["fetcher"].fetch_articles.return_value = [
        first_article,
        second_article,
    ]

    articles = collection_setup["service"].collect_feed("example-feed")

    assert len(articles) == 1
    assert articles[0] == first_article


def test_collection_service_retains_different_articles(collection_setup):
    """Retain articles with different URLs."""

    first_article = RSSArticle(
        source_id="example-news",
        title="First article",
        article_url="https://example.com/news/first",
    )

    second_article = RSSArticle(
        source_id="example-news",
        title="Second article",
        article_url="https://example.com/news/second",
    )

    collection_setup["fetcher"].fetch_articles.return_value = [
        first_article,
        second_article,
    ]

    articles = collection_setup["service"].collect_feed("example-feed")

    assert articles == [first_article, second_article]


def test_collection_service_remembers_urls_across_calls(collection_setup):
    """Do not return an article already collected in an earlier call."""

    article = RSSArticle(
        source_id="example-news",
        title="Previously collected article",
        article_url="https://example.com/news/story",
    )

    collection_setup["fetcher"].fetch_articles.return_value = [article]

    first_result = collection_setup["service"].collect_feed("example-feed")
    second_result = collection_setup["service"].collect_feed("example-feed")

    assert first_result == [article]
    assert second_result == []


def test_collection_service_can_reset_deduplication(collection_setup):
    """Allow previously seen URLs to be processed again after reset."""

    article = RSSArticle(
        source_id="example-news",
        title="Example article",
        article_url="https://example.com/news/story",
    )

    service = collection_setup["service"]
    collection_setup["fetcher"].fetch_articles.return_value = [article]

    first_result = service.collect_feed("example-feed")

    service.deduplicator.reset()

    second_result = service.collect_feed("example-feed")

    assert first_result == [article]
    assert second_result == [article]

def test_collection_service_persists_articles(collection_setup, tmp_path):
    """Persist collected article metadata in the SQLite database."""

    repository = ArticleRepository(tmp_path / "test_worldscope.db")

    service = RSSCollectionService(
        feed_registry=collection_setup["feed_registry"],
        source_registry=collection_setup["source_registry"],
        policy_validator=collection_setup["policy_validator"],
        fetcher=collection_setup["fetcher"],
        article_repository=repository,
    )

    article = RSSArticle(
        source_id="example-news",
        title="SQLite persistence test",
        article_url="https://example.com/news/persistence-test",
    )

    collection_setup["fetcher"].fetch_articles.return_value = [article]

    collected_articles = service.collect_feed("example-feed")

    saved_articles = repository.get_articles_by_source("example-news")

    assert collected_articles == [article]
    assert repository.get_article_count() == 1
    assert len(saved_articles) == 1
    assert saved_articles[0]["title"] == "SQLite persistence test"
    assert (
        saved_articles[0]["article_url"]
        == "https://example.com/news/persistence-test"
    )


def test_collection_service_prevents_duplicate_database_records(
    collection_setup,
    tmp_path,
):
    """Prevent duplicate records even after in-memory deduplication resets."""

    repository = ArticleRepository(tmp_path / "test_worldscope.db")

    service = RSSCollectionService(
        feed_registry=collection_setup["feed_registry"],
        source_registry=collection_setup["source_registry"],
        policy_validator=collection_setup["policy_validator"],
        fetcher=collection_setup["fetcher"],
        article_repository=repository,
    )

    article = RSSArticle(
        source_id="example-news",
        title="Duplicate persistence test",
        article_url="https://example.com/news/duplicate-test",
    )

    collection_setup["fetcher"].fetch_articles.return_value = [article]

    first_result = service.collect_feed("example-feed")

    # Simulate a later collection cycle with a fresh deduplication state.
    service.deduplicator.reset()

    second_result = service.collect_feed("example-feed")

    assert first_result == [article]
    assert second_result == [article]

    # The repository must still contain only one database record.
    assert repository.get_article_count() == 1


def test_collection_service_does_not_store_summary_by_default(
    collection_setup,
    tmp_path,
):
    """Do not persist RSS summaries without explicit permission."""

    repository = ArticleRepository(tmp_path / "metadata_only.db")

    service = RSSCollectionService(
        feed_registry=collection_setup["feed_registry"],
        source_registry=collection_setup["source_registry"],
        policy_validator=collection_setup["policy_validator"],
        fetcher=collection_setup["fetcher"],
        article_repository=repository,
    )

    article = RSSArticle(
        source_id="example-news",
        title="Metadata-only article",
        article_url="https://example.com/news/metadata-only",
        summary="This summary must not be stored.",
    )

    collection_setup["fetcher"].fetch_articles.return_value = [article]

    service.collect_feed("example-feed")

    saved_articles = repository.get_articles_by_source("example-news")

    assert len(saved_articles) == 1
    assert saved_articles[0]["title"] == "Metadata-only article"
    assert saved_articles[0]["summary"] is None


def test_collection_service_stores_permitted_excerpt(
    collection_setup,
    tmp_path,
):
    """Store an RSS summary when excerpt retention is explicitly approved."""

    repository = ArticleRepository(tmp_path / "permitted_excerpt.db")

    source = collection_setup["source_registry"].get_source(
        "example-news"
    )

    source.retention_mode = "permitted_excerpt"
    source.store_excerpt = True
    source.permission_status = "approved"

    service = RSSCollectionService(
        feed_registry=collection_setup["feed_registry"],
        source_registry=collection_setup["source_registry"],
        policy_validator=collection_setup["policy_validator"],
        fetcher=collection_setup["fetcher"],
        article_repository=repository,
    )

    article = RSSArticle(
        source_id="example-news",
        title="Permitted excerpt article",
        article_url="https://example.com/news/permitted-excerpt",
        summary="This excerpt has explicit retention permission.",
    )

    collection_setup["fetcher"].fetch_articles.return_value = [article]

    service.collect_feed("example-feed")

    saved_articles = repository.get_articles_by_source("example-news")

    assert len(saved_articles) == 1
    assert (
        saved_articles[0]["summary"]
        == "This excerpt has explicit retention permission."
    )
