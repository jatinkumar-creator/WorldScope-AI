
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from worldscope.database.article_repository import ArticleRepository
from worldscope.database.content_retention_repository import (
    ContentRetentionPermissionRepository,
)
from worldscope.ingestion.access_policy import SourcePolicyValidator
from worldscope.ingestion.models import NewsSource
from worldscope.ingestion.retention_models import (
    ContentRetentionPermission,
)
from worldscope.ingestion.robots_checker import RobotsChecker
from worldscope.ingestion.rss.collection_service import (
    CollectionPolicyError,
    FeedCollectionError,
    RSSCollectionService,
)
from worldscope.ingestion.rss.feed_fetcher import SecureRSSFeedFetcher
from worldscope.ingestion.rss.feed_registry import RSSFeedRegistry
from worldscope.ingestion.rss.models import RSSFeed
from worldscope.ingestion.source_registry import SourceRegistry

RSS_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
    <channel>
        <title>Example News</title>
        <link>https://example.com</link>
        <description>Example news feed</description>
        <item>
            <title>Global Technology Update</title>
            <link>https://example.com/article-1</link>
            <description>A technology news update.</description>
        </item>
        <item>
            <title>Global Economy Update</title>
            <link>https://example.com/article-2</link>
            <description>An economy news update.</description>
        </item>
    </channel>
</rss>
"""


@pytest.fixture
def rss_collection_environment(monkeypatch, tmp_path):
    """Build the real RSS collection pipeline without external networking."""

    source_registry = SourceRegistry()
    feed_registry = RSSFeedRegistry()

    source = NewsSource(
        source_id="example-news",
        name="Example News",
        base_url="https://example.com",
        country="Global",
        languages=["en"],
        collection_method="rss",
        enabled=True,
        permission_status="approved",
        robots_review_status="approved",
        terms_review_status="approved",
        robots_check_required=True,
    )

    feed = RSSFeed(
        source_id="example-news",
        feed_url="https://example.com/rss.xml",
        enabled=True,
        feed_id="example-feed",
    )

    source_registry.add_source(source)
    feed_registry.add_feed(feed)

    # Create the RSS fetcher.
    fetcher = SecureRSSFeedFetcher()

    # Track RSS fetch operations without making real network requests.
    mock_fetch_content = Mock(return_value=RSS_XML)

    monkeypatch.setattr(
        fetcher,
        "fetch_content",
        mock_fetch_content,
    )

    # Create the real RobotsChecker.
    robots_checker = RobotsChecker()

    # Mock the robots.txt HTTP response.
    # This response permits all URLs on the example.com domain.
    robots_response = SimpleNamespace(
        status_code=200,
        final_url="https://example.com/robots.txt",
        content=b"User-agent: *\nAllow: /\n",
    )

    monkeypatch.setattr(
        robots_checker.http_client,
        "fetch_response",
        lambda url: robots_response,
    )

    # Use isolated SQLite databases for each test.
    article_repository = ArticleRepository(
        tmp_path / "articles.db"
    )

    retention_repository = ContentRetentionPermissionRepository(
        tmp_path / "permissions.db"
    )

    # Build the RSS collection service.
    service = RSSCollectionService(
        feed_registry=feed_registry,
        source_registry=source_registry,
        policy_validator=SourcePolicyValidator(),
        fetcher=fetcher,
        article_repository=article_repository,
        retention_repository=retention_repository,
        robots_checker=robots_checker,
    )

    return {
        "service": service,
        "feed": feed,
        "fetcher": fetcher,
        "mock_fetch_content": mock_fetch_content,
        "source": source,
        "robots_checker": robots_checker,
        "article_repository": article_repository,
        "retention_repository": retention_repository,
    }


def create_approved_permission(content_type: str):
    """Create a currently valid retention approval for testing."""

    return ContentRetentionPermission(
        source_id="example-news",
        content_type=content_type,
        permission_status="approved",
        evidence_reference="https://example.com/permission",
        reviewed_by="integration-test",
        reviewed_at_utc=datetime.now(UTC) - timedelta(minutes=5),
        expires_at_utc=datetime.now(UTC) + timedelta(days=30),
        notes="Approved for integration testing.",
    )


def test_rss_collection_end_to_end(rss_collection_environment):
    """Collect and parse articles from an approved RSS publisher."""

    service = rss_collection_environment["service"]

    articles = service.collect_feed("example-feed")

    assert len(articles) == 2

    assert articles[0].source_id == "example-news"
    assert articles[0].title == "Global Technology Update"
    assert (
        articles[0].article_url
        == "https://example.com/article-1"
    )

    assert articles[1].title == "Global Economy Update"


def test_rss_collection_rejects_unapproved_publisher(
    rss_collection_environment,
):
    """Reject a publisher whose permission is not approved."""

    source = rss_collection_environment["source"]
    source.permission_status = "pending_review"

    service = rss_collection_environment["service"]

    with pytest.raises(CollectionPolicyError):
        service.collect_feed("example-feed")


def test_rss_collection_rejects_unapproved_robots_review(
    rss_collection_environment,
):
    """Reject a publisher whose robots review is pending."""

    source = rss_collection_environment["source"]
    source.robots_review_status = "pending_review"

    service = rss_collection_environment["service"]

    with pytest.raises(CollectionPolicyError):
        service.collect_feed("example-feed")


def test_rss_collection_rejects_unapproved_terms_review(
    rss_collection_environment,
):
    """Reject a publisher whose terms review is pending."""

    source = rss_collection_environment["source"]
    source.terms_review_status = "pending_review"

    service = rss_collection_environment["service"]

    with pytest.raises(CollectionPolicyError):
        service.collect_feed("example-feed")


def test_rss_collection_rejects_disabled_feed(
    rss_collection_environment,
):
    """Reject a disabled feed before attempting collection."""

    feed_registry = rss_collection_environment["service"].feed_registry

    disabled_feed = RSSFeed(
        source_id="example-news",
        feed_url="https://example.com/disabled-rss.xml",
        enabled=False,
        feed_id="disabled-feed",
    )

    feed_registry.add_feed(disabled_feed)

    service = rss_collection_environment["service"]

    with pytest.raises(FeedCollectionError):
        service.collect_feed("disabled-feed")


def test_rss_collection_does_not_persist_without_metadata_permission(
    rss_collection_environment,
):
    """Metadata approval is required before articles can be persisted."""

    service = rss_collection_environment["service"]
    article_repository = rss_collection_environment["article_repository"]

    articles = service.collect_feed("example-feed")

    assert len(articles) == 2
    assert article_repository.get_article_count() == 0


def test_rss_collection_persists_without_excerpt_when_excerpt_permission_missing(
    rss_collection_environment,
):
    """Articles are stored without summaries when excerpt is not approved."""

    service = rss_collection_environment["service"]
    article_repository = rss_collection_environment["article_repository"]
    retention_repository = rss_collection_environment["retention_repository"]

    retention_repository.save_permission(
        create_approved_permission("metadata")
    )

    articles = service.collect_feed("example-feed")

    stored_articles = article_repository.get_articles_by_source(
        "example-news"
    )

    assert len(articles) == 2
    assert len(stored_articles) == 2

    assert all(
        article["summary"] is None
        for article in stored_articles
    )


def test_rss_collection_persists_excerpt_when_approved(
    rss_collection_environment,
):
    """Persist summaries when metadata and excerpt are approved."""

    service = rss_collection_environment["service"]
    source = rss_collection_environment["source"]
    article_repository = rss_collection_environment["article_repository"]
    retention_repository = rss_collection_environment["retention_repository"]

    source.store_excerpt = True
    source.retention_mode = "permitted_excerpt"

    retention_repository.save_permission(
        create_approved_permission("metadata")
    )
    retention_repository.save_permission(
        create_approved_permission("excerpt")
    )

    articles = service.collect_feed("example-feed")

    stored_articles = article_repository.get_articles_by_source(
        "example-news"
    )

    assert len(articles) == 2
    assert len(stored_articles) == 2

    assert all(
        article["summary"] is not None
        for article in stored_articles
    )


def test_rss_collection_does_not_persist_excerpt_when_source_flag_disabled(
    rss_collection_environment,
):
    """Do not persist summaries when the publisher excerpt flag is disabled."""

    service = rss_collection_environment["service"]
    source = rss_collection_environment["source"]
    article_repository = rss_collection_environment["article_repository"]
    retention_repository = rss_collection_environment["retention_repository"]

    source.store_excerpt = False

    retention_repository.save_permission(
        create_approved_permission("metadata")
    )
    retention_repository.save_permission(
        create_approved_permission("excerpt")
    )

    service.collect_feed("example-feed")

    stored_articles = article_repository.get_articles_by_source(
        "example-news"
    )

    assert len(stored_articles) == 2

    assert all(
        article["summary"] is None
        for article in stored_articles
    )


def test_rss_collection_does_not_persist_with_rejected_metadata_permission(
    rss_collection_environment,
):
    """Rejected metadata permission must prevent article persistence."""

    service = rss_collection_environment["service"]
    article_repository = rss_collection_environment["article_repository"]
    retention_repository = rss_collection_environment["retention_repository"]

    rejected_permission = ContentRetentionPermission(
        source_id="example-news",
        content_type="metadata",
        permission_status="rejected",
        notes="Metadata retention permission rejected for testing.",
    )

    retention_repository.save_permission(rejected_permission)

    articles = service.collect_feed("example-feed")

    assert len(articles) == 2
    assert article_repository.get_article_count() == 0


def test_rss_collection_does_not_persist_with_expired_metadata_permission(
    rss_collection_environment,
):
    """Expired metadata permission must prevent article persistence."""

    service = rss_collection_environment["service"]
    article_repository = rss_collection_environment["article_repository"]
    retention_repository = rss_collection_environment["retention_repository"]

    now = datetime.now(UTC)

    expired_permission = ContentRetentionPermission(
        source_id="example-news",
        content_type="metadata",
        permission_status="approved",
        evidence_reference="https://example.com/permission",
        reviewed_by="integration-test",
        reviewed_at_utc=now - timedelta(days=30),
        expires_at_utc=now - timedelta(days=1),
        notes="Expired metadata permission for testing.",
    )

    retention_repository.save_permission(expired_permission)

    articles = service.collect_feed("example-feed")

    assert len(articles) == 2
    assert article_repository.get_article_count() == 0


def test_rss_collection_rejects_retention_after_permission_withdrawal(
    rss_collection_environment,
):
    """A later rejection must override an earlier approval."""

    service = rss_collection_environment["service"]
    article_repository = rss_collection_environment["article_repository"]
    retention_repository = rss_collection_environment["retention_repository"]

    approved_permission = create_approved_permission("metadata")
    retention_repository.save_permission(approved_permission)

    rejected_permission = ContentRetentionPermission(
        source_id="example-news",
        content_type="metadata",
        permission_status="rejected",
        evidence_reference="https://example.com/permission-review",
        reviewed_by="integration-test",
        reviewed_at_utc=datetime.now(UTC),
        notes="Metadata retention permission withdrawn.",
    )

    retention_repository.save_permission(rejected_permission)

    articles = service.collect_feed("example-feed")

    history = retention_repository.get_permission_history(
        "example-news",
        "metadata",
    )

    assert len(articles) == 2
    assert article_repository.get_article_count() == 0
    assert len(history) == 2
    assert history[0].permission_status == "rejected"
    assert history[1].permission_status == "approved"

    assert retention_repository.is_retention_allowed(
        "example-news",
        "metadata",
    ) is False


def test_rss_collection_can_persist_after_metadata_permission_is_approved(
    rss_collection_environment,
):
    """Allow persistence when metadata permission is granted later."""

    service = rss_collection_environment["service"]
    article_repository = rss_collection_environment["article_repository"]
    retention_repository = rss_collection_environment["retention_repository"]

    # First collection: metadata permission has not been granted.
    first_collection = service.collect_feed("example-feed")

    assert len(first_collection) == 2
    assert article_repository.get_article_count() == 0

    # Grant metadata retention permission.
    retention_repository.save_permission(
        create_approved_permission("metadata")
    )

    # Second collection: use the same service and deduplicator.
    second_collection = service.collect_feed("example-feed")

    stored_articles = article_repository.get_articles_by_source(
        "example-news"
    )

    assert len(second_collection) == 2
    assert article_repository.get_article_count() == 2
    assert len(stored_articles) == 2


def test_rss_collection_rejects_disallowed_robots_url(
    rss_collection_environment,
    monkeypatch,
):
    """Do not fetch an RSS feed disallowed by robots.txt."""

    service = rss_collection_environment["service"]
    mock_fetch_content = rss_collection_environment["mock_fetch_content"]
    robots_checker = rss_collection_environment["robots_checker"]

    disallowed_response = SimpleNamespace(
        status_code=200,
        final_url="https://example.com/robots.txt",
        content=b"User-agent: *\nDisallow: /rss.xml\n",
    )

    monkeypatch.setattr(
        robots_checker.http_client,
        "fetch_response",
        lambda url: disallowed_response,
    )

    with pytest.raises(
        CollectionPolicyError,
        match="robots",
    ):
        service.collect_feed("example-feed")

    # The RSS feed must not be fetched after robots.txt denies access.
    mock_fetch_content.assert_not_called()


def test_rss_collection_rejects_unavailable_robots(
    rss_collection_environment,
    monkeypatch,
):
    """Fail closed when robots.txt cannot be retrieved."""

    service = rss_collection_environment["service"]
    mock_fetch_content = rss_collection_environment["mock_fetch_content"]
    robots_checker = rss_collection_environment["robots_checker"]

    unavailable_response = SimpleNamespace(
        status_code=503,
        final_url="https://example.com/robots.txt",
        content=b"",
    )

    monkeypatch.setattr(
        robots_checker.http_client,
        "fetch_response",
        lambda url: unavailable_response,
    )

    with pytest.raises(
        CollectionPolicyError,
        match="robots",
    ):
        service.collect_feed("example-feed")

    # The RSS feed must not be fetched if robots.txt is unavailable.
    mock_fetch_content.assert_not_called()


def test_rss_collection_checks_robots_before_fetching(
    rss_collection_environment,
):
    """Check robots authorization before fetching the RSS feed."""

    service = rss_collection_environment["service"]
    mock_fetch_content = rss_collection_environment["mock_fetch_content"]

    articles = service.collect_feed("example-feed")

    assert len(articles) == 2

    # The mocked robots response permits the feed.
    # The RSS feed should therefore be fetched exactly once.
    mock_fetch_content.assert_called_once()
