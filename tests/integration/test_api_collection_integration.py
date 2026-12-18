
import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from worldscope.database.article_repository import ArticleRepository
from worldscope.database.content_retention_repository import (
    ContentRetentionPermissionRepository,
)
from worldscope.ingestion.access_policy import SourcePolicyValidator
from worldscope.ingestion.api_connectors.collector import (
    APICollectionService,
)
from worldscope.ingestion.api_connectors.config_loader import (
    load_api_endpoint_config,
)
from worldscope.ingestion.models import NewsSource
from worldscope.ingestion.retention_models import (
    ContentRetentionPermission,
)
from worldscope.ingestion.robots_checker import (
    RobotsChecker,
    RobotsDecision,
)
from worldscope.ingestion.rss.collection_service import RSSCollectionService
from worldscope.ingestion.rss.deduplication import ArticleDeduplicator
from worldscope.ingestion.rss.feed_fetcher import SecureRSSFeedFetcher
from worldscope.ingestion.rss.feed_registry import RSSFeedRegistry
from worldscope.ingestion.rss.models import RSSFeed
from worldscope.ingestion.secure_http.client import (
    SecureHTTPClient,
    SecureHTTPResponse,
)
from worldscope.ingestion.source_registry import SourceRegistry

ENDPOINT_URL = "https://api.example.com/news"

API_PAYLOAD = {
    "data": [
        {
            "headline": "Global Technology Update",
            "url": "https://api.example.com/article-1",
            "published": "2026-12-15T10:00:00+00:00",
            "author": "News Desk",
            "description": "A technology update.",
        },
        {
            "headline": "Global Economy Update",
            "url": "https://api.example.com/article-2",
            "published": "2026-12-15T11:00:00+00:00",
            "author": "Economy Desk",
            "description": "An economy update.",
        },
        {
            "headline": "Duplicate Technology Update",
            "url": (
                "https://api.example.com/article-1"
                "?utm_source=integration-test"
            ),
            "published": "2026-12-15T10:00:00+00:00",
            "author": "News Desk",
            "description": "A duplicate record.",
        },
    ],
}


@pytest.fixture
def api_collection_environment(monkeypatch, tmp_path):
    """Build the real API collection pipeline without external networking."""

    source_registry = SourceRegistry()

    source = NewsSource(
        source_id="example-api",
        name="Example API News",
        base_url="https://api.example.com",
        country="Global",
        languages=["en"],
        collection_method="api",
        enabled=True,
        permission_status="approved",
        robots_review_status="approved",
        terms_review_status="approved",
        robots_check_required=True,
    )

    source_registry.add_source(source)

    # Load an actual temporary YAML configuration.
    config_path = tmp_path / "api_endpoints.yaml"
    config_path.write_text(
        """
schema_version: 1
api_endpoints:
  - endpoint_id: example-news-endpoint
    source_id: example-api
    endpoint_url: https://api.example.com/news
    records_path: data
    enabled: true
    fields:
      title: headline
      article_url: url
      published_at: published
      author: author
      summary: description
""",
        encoding="utf-8",
    )

    endpoints = load_api_endpoint_config(
        config_path,
        source_registry,
    )
    endpoint = endpoints[0]

    # Use real client/checker instances but mock their external operations.
    http_client = SecureHTTPClient()
    robots_checker = RobotsChecker()

    response = SecureHTTPResponse(
        content=json.dumps(API_PAYLOAD).encode("utf-8"),
        status_code=200,
        content_type="application/json; charset=utf-8",
        final_url=ENDPOINT_URL,
    )

    monkeypatch.setattr(
        http_client,
        "fetch_response",
        lambda url: response,
    )

    monkeypatch.setattr(
        robots_checker,
        "check",
        lambda website_url, target_url, source_id: RobotsDecision(
            allowed=True,
            status="allowed",
            reason="Approved by integration-test fixture.",
        ),
    )

    article_repository = ArticleRepository(
        tmp_path / "articles.db",
    )

    retention_repository = ContentRetentionPermissionRepository(
        tmp_path / "permissions.db",
    )

    service = APICollectionService(
        source_registry=source_registry,
        policy_validator=SourcePolicyValidator(),
        http_client=http_client,
        robots_checker=robots_checker,
        article_repository=article_repository,
        retention_repository=retention_repository,
    )

    return {
        "service": service,
        "source": source,
        "endpoint": endpoint,
        "article_repository": article_repository,
        "retention_repository": retention_repository,
    }


def create_approved_permission(content_type: str):
    """Create a currently valid retention approval for testing."""

    return ContentRetentionPermission(
        source_id="example-api",
        content_type=content_type,
        permission_status="approved",
        evidence_reference="https://api.example.com/permission",
        reviewed_by="integration-test",
        reviewed_at_utc=datetime.now(UTC) - timedelta(minutes=5),
        expires_at_utc=datetime.now(UTC) + timedelta(days=30),
        notes="Approved for integration testing.",
    )


def test_api_collection_end_to_end(api_collection_environment):
    """Load configuration, collect JSON and persist permitted metadata."""

    service = api_collection_environment["service"]
    repository = api_collection_environment["article_repository"]
    permissions = api_collection_environment["retention_repository"]

    permissions.save_permission(
        create_approved_permission("metadata"),
    )

    articles = service.collect_endpoint(
        api_collection_environment["endpoint"],
    )

    stored_articles = repository.get_articles_by_source("example-api")

    # Three API records contain only two unique article URLs.
    assert len(articles) == 2
    assert repository.get_article_count() == 2
    assert len(stored_articles) == 2

    assert articles[0].title == "Global Technology Update"
    assert articles[1].title == "Global Economy Update"

    # Excerpts and full text are not retained without permission.
    assert all(article["summary"] is None for article in stored_articles)
    assert all(article["full_text"] is None for article in stored_articles)


def test_api_collection_does_not_persist_without_metadata_permission(
    api_collection_environment,
):
    """Articles must not be persisted without metadata approval."""

    service = api_collection_environment["service"]
    repository = api_collection_environment["article_repository"]

    articles = service.collect_endpoint(
        api_collection_environment["endpoint"],
    )

    assert len(articles) == 2
    assert repository.get_article_count() == 0


def test_api_collection_can_persist_after_metadata_permission_is_approved(
    api_collection_environment,
):
    """Denied retention must not permanently mark URLs as duplicates."""

    service = api_collection_environment["service"]
    repository = api_collection_environment["article_repository"]
    permissions = api_collection_environment["retention_repository"]

    # First collection: metadata permission is missing.
    first_result = service.collect_endpoint(
        api_collection_environment["endpoint"],
    )

    assert len(first_result) == 2
    assert repository.get_article_count() == 0

    # Second collection: grant metadata permission.
    permissions.save_permission(
        create_approved_permission("metadata"),
    )

    second_result = service.collect_endpoint(
        api_collection_environment["endpoint"],
    )

    assert len(second_result) == 2
    assert repository.get_article_count() == 2


def test_api_collection_persists_excerpt_only_when_approved(
    api_collection_environment,
):
    """Summaries require both source-level and retention approval."""

    service = api_collection_environment["service"]
    source = api_collection_environment["source"]
    repository = api_collection_environment["article_repository"]
    permissions = api_collection_environment["retention_repository"]

    source.store_excerpt = True
    source.retention_mode = "permitted_excerpt"

    permissions.save_permission(
        create_approved_permission("metadata"),
    )
    permissions.save_permission(
        create_approved_permission("excerpt"),
    )

    service.collect_endpoint(
        api_collection_environment["endpoint"],
    )

    stored_articles = repository.get_articles_by_source("example-api")

    assert len(stored_articles) == 2
    assert all(article["summary"] is not None for article in stored_articles)
    assert all(article["full_text"] is None for article in stored_articles)



def test_rss_and_api_collectors_share_deduplication(
    api_collection_environment,
    monkeypatch,
):
    """Prevent the same article from being collected by both pipelines."""

    api_env = api_collection_environment

    # Both collectors will share the same deduplicator and database.
    shared_deduplicator = ArticleDeduplicator()
    article_repository = api_env["article_repository"]
    retention_repository = api_env["retention_repository"]

    # Rebuild the API service with the shared deduplicator.
    api_service = APICollectionService(
        source_registry=api_env["service"].source_registry,
        policy_validator=api_env["service"].policy_validator,
        http_client=api_env["service"].http_client,
        robots_checker=api_env["service"].robots_checker,
        deduplicator=shared_deduplicator,
        article_repository=article_repository,
        retention_repository=retention_repository,
    )

    # Create a separate, approved RSS publisher.
    rss_source_registry = SourceRegistry()
    rss_feed_registry = RSSFeedRegistry()

    rss_source = NewsSource(
        source_id="example-rss",
        name="Example RSS News",
        base_url="https://example.com",
        country="Global",
        languages=["en"],
        collection_method="rss",
        enabled=True,
        permission_status="approved",
        robots_review_status="approved",
        terms_review_status="approved",
    )
    rss_source_registry.add_source(rss_source)

    rss_feed = RSSFeed(
        source_id="example-rss",
        feed_url="https://example.com/rss.xml",
        enabled=True,
        feed_id="example-rss-feed",
    )
    rss_feed_registry.add_feed(rss_feed)

    # The RSS feed contains an article already present in the API payload.
    rss_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0">
        <channel>
            <title>Example RSS News</title>
            <link>https://example.com</link>
            <description>Integration test feed</description>
            <item>
                <title>Duplicate Technology Update</title>
                <link>https://api.example.com/article-1</link>
                <description>A duplicate article.</description>
            </item>
        </channel>
    </rss>
    """

    rss_fetcher = SecureRSSFeedFetcher()
    monkeypatch.setattr(
        rss_fetcher,
        "fetch_content",
        lambda feed_url: rss_xml,
    )
    robots_checker = Mock(spec=RobotsChecker)
    robots_checker.check.return_value = SimpleNamespace(
        allowed=True,
        status="allowed",
        reason="Robots policy permits collection.",
        audit_record=None,
   )

    rss_service = RSSCollectionService(
        feed_registry=rss_feed_registry,
        source_registry=rss_source_registry,
        policy_validator=SourcePolicyValidator(),
        fetcher=rss_fetcher,
        robots_checker=robots_checker,
        deduplicator=shared_deduplicator,
        article_repository=article_repository,
        retention_repository=retention_repository,
    )

    # Grant metadata retention permission independently to both publishers.
    retention_repository.save_permission(
        create_approved_permission("metadata")
    )

    retention_repository.save_permission(
        ContentRetentionPermission(
            source_id="example-rss",
            content_type="metadata",
            permission_status="approved",
            evidence_reference="https://example.com/permission",
            reviewed_by="integration-test",
            reviewed_at_utc=datetime.now(UTC) - timedelta(minutes=5),
            expires_at_utc=datetime.now(UTC) + timedelta(days=30),
            notes="Approved for integration testing.",
        )
    )

    # First collect the API articles.
    api_articles = api_service.collect_endpoint(api_env["endpoint"])

    assert len(api_articles) == 2
    assert article_repository.get_article_count() == 2

    # RSS encounters the same normalized article URL.
    rss_articles = rss_service.collect_feed("example-rss-feed")

    # The shared deduplicator must reject the duplicate.
    assert len(rss_articles) == 0

    # The shared database must not contain another copy.
    assert article_repository.get_article_count() == 2

    # Confirm the shared deduplicator recorded both API article URLs.
    assert shared_deduplicator.count() == 2
