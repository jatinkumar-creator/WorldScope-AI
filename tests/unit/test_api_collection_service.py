
import json
from datetime import UTC, datetime

import pytest

from worldscope.database.article_repository import ArticleRepository
from worldscope.database.content_retention_repository import (
    ContentRetentionPermissionRepository,
)
from worldscope.ingestion.access_policy import SourcePolicyValidator
from worldscope.ingestion.api_connectors.collector import (
    APICollectionError,
    APICollectionPolicyError,
    APICollectionService,
)
from worldscope.ingestion.api_connectors.models import (
    APIEndpoint,
    APIFieldMapping,
)
from worldscope.ingestion.models import NewsSource
from worldscope.ingestion.retention_models import (
    ContentRetentionPermission,
)
from worldscope.ingestion.robots_checker import (
    RobotsChecker,
    RobotsDecision,
)
from worldscope.ingestion.secure_http.client import (
    SecureHTTPClient,
    SecureHTTPResponse,
)
from worldscope.ingestion.source_registry import SourceRegistry


@pytest.fixture
def source_registry():
    registry = SourceRegistry()

    registry.add_source(
        NewsSource(
            source_id="example_news",
            name="Example News",
            base_url="https://example.com",
            country="Global",
            languages=["en"],
            collection_method="api",
            enabled=True,
            permission_status="approved",
            robots_review_status="approved",
            terms_review_status="approved",
        )
    )

    return registry


@pytest.fixture
def endpoint():
    return APIEndpoint(
        endpoint_id="example_news_api",
        source_id="example_news",
        endpoint_url="https://example.com/api/news",
        records_path="articles",
        enabled=True,
        fields=APIFieldMapping(
            title="headline",
            article_url="url",
            published_at="published",
            author="author",
            summary="description",
        ),
    )


@pytest.fixture
def api_payload():
    return {
        "articles": [
            {
                "headline": "Global Technology Update",
                "url": "https://example.com/article-1",
                "published": "2026-12-16T10:00:00Z",
                "author": "Example News Desk",
                "description": "A technology update.",
            }
        ]
    }


@pytest.fixture
def collection_environment(
    monkeypatch,
    source_registry,
    endpoint,
    api_payload,
):
    http_client = SecureHTTPClient()
    robots_checker = RobotsChecker()

    response = SecureHTTPResponse(
        content=json.dumps(api_payload).encode("utf-8"),
        status_code=200,
        content_type="application/json; charset=utf-8",
        final_url=endpoint.endpoint_url,
    )

    monkeypatch.setattr(
        http_client,
        "fetch_response",
        lambda url: response,
    )

    monkeypatch.setattr(
        robots_checker,
        "check",
        lambda website_url, target_url, source_id=None: (
            RobotsDecision(
                allowed=True,
                status="allowed",
                reason="Allowed by test robots policy.",
            )
        ),
    )

    service = APICollectionService(
        source_registry=source_registry,
        policy_validator=SourcePolicyValidator(),
        http_client=http_client,
        robots_checker=robots_checker,
    )

    return {
        "service": service,
        "endpoint": endpoint,
        "source": source_registry.get_source("example_news"),
        "http_client": http_client,
        "robots_checker": robots_checker,
    }


def test_collect_valid_api_articles(collection_environment):
    service = collection_environment["service"]
    endpoint = collection_environment["endpoint"]

    articles = service.collect_endpoint(endpoint)

    assert len(articles) == 1
    assert articles[0].source_id == "example_news"
    assert articles[0].title == "Global Technology Update"
    assert articles[0].article_url == (
        "https://example.com/article-1"
    )


def test_rejects_disabled_endpoint(collection_environment):
    endpoint = collection_environment["endpoint"]
    endpoint = APIEndpoint(
        endpoint_id=endpoint.endpoint_id,
        source_id=endpoint.source_id,
        endpoint_url=endpoint.endpoint_url,
        records_path=endpoint.records_path,
        fields=endpoint.fields,
        enabled=False,
    )

    with pytest.raises(APICollectionError, match="disabled"):
        collection_environment["service"].collect_endpoint(endpoint)


def test_rejects_unapproved_source(collection_environment):
    source = collection_environment["source"]
    source.permission_status = "pending_review"

    with pytest.raises(APICollectionPolicyError):
        collection_environment["service"].collect_endpoint(
            collection_environment["endpoint"]
        )


def test_rejects_non_api_source(collection_environment):
    source = collection_environment["source"]
    source.collection_method = "rss"

    with pytest.raises(APICollectionPolicyError, match="API collection"):
        collection_environment["service"].collect_endpoint(
            collection_environment["endpoint"]
        )


def test_rejects_endpoint_from_another_origin(
    collection_environment,
):
    endpoint = collection_environment["endpoint"]

    invalid_endpoint = APIEndpoint(
        endpoint_id=endpoint.endpoint_id,
        source_id=endpoint.source_id,
        endpoint_url="https://other.example/api/news",
        records_path=endpoint.records_path,
        fields=endpoint.fields,
        enabled=True,
    )

    with pytest.raises(APICollectionPolicyError, match="origin"):
        collection_environment["service"].collect_endpoint(
            invalid_endpoint
        )


def test_rejects_robots_denied_endpoint(collection_environment):
    collection_environment["service"].robots_checker.check = (
        lambda website_url, target_url, source_id=None: (
            RobotsDecision(
                allowed=False,
                status="disallowed",
                reason="Blocked by robots.txt.",
            )
        )
    )

    with pytest.raises(APICollectionPolicyError, match="Robots"):
        collection_environment["service"].collect_endpoint(
            collection_environment["endpoint"]
        )


def test_rejects_non_json_content_type(collection_environment):
    http_client = collection_environment["http_client"]
    endpoint = collection_environment["endpoint"]

    http_client.fetch_response = lambda url: SecureHTTPResponse(
        content=b"<html>Not JSON</html>",
        status_code=200,
        content_type="text/html",
        final_url=endpoint.endpoint_url,
    )

    with pytest.raises(APICollectionError, match="JSON content type"):
        collection_environment["service"].collect_endpoint(endpoint)


def test_rejects_non_200_response(collection_environment):
    http_client = collection_environment["http_client"]
    endpoint = collection_environment["endpoint"]

    http_client.fetch_response = lambda url: SecureHTTPResponse(
        content=b'{"articles": []}',
        status_code=503,
        content_type="application/json",
        final_url=endpoint.endpoint_url,
    )

    with pytest.raises(APICollectionError, match="HTTP 503"):
        collection_environment["service"].collect_endpoint(endpoint)


def test_rejects_cross_origin_redirect(collection_environment):
    http_client = collection_environment["http_client"]
    endpoint = collection_environment["endpoint"]

    http_client.fetch_response = lambda url: SecureHTTPResponse(
        content=b'{"articles": []}',
        status_code=200,
        content_type="application/json",
        final_url="https://other.example/api/news",
    )

    with pytest.raises(APICollectionPolicyError, match="redirected"):
        collection_environment["service"].collect_endpoint(endpoint)


def test_rejects_malformed_json_response(collection_environment):
    http_client = collection_environment["http_client"]
    endpoint = collection_environment["endpoint"]

    http_client.fetch_response = lambda url: SecureHTTPResponse(
        content=b"not-json",
        status_code=200,
        content_type="application/json",
        final_url=endpoint.endpoint_url,
    )

    with pytest.raises(APICollectionError, match="parse"):
        collection_environment["service"].collect_endpoint(endpoint)


def test_rejects_disabled_source(collection_environment):
    source = collection_environment["source"]
    source.enabled = False

    with pytest.raises(APICollectionPolicyError, match="disabled"):
        collection_environment["service"].collect_endpoint(
            collection_environment["endpoint"]
        )


def test_deduplicates_repeated_article_urls(collection_environment):
    service = collection_environment["service"]
    endpoint = collection_environment["endpoint"]

    first_result = service.collect_endpoint(endpoint)
    second_result = service.collect_endpoint(endpoint)

    assert len(first_result) == 1
    assert len(second_result) == 0


def test_rejects_missing_content_type(collection_environment):
    http_client = collection_environment["http_client"]
    endpoint = collection_environment["endpoint"]

    http_client.fetch_response = lambda url: SecureHTTPResponse(
        content=b'{"articles": []}',
        status_code=200,
        content_type=None,
        final_url=endpoint.endpoint_url,
    )

    with pytest.raises(APICollectionError, match="JSON content type"):
        collection_environment["service"].collect_endpoint(endpoint)



def approved_permission(source_id, content_type):
    return ContentRetentionPermission(
        source_id=source_id,
        content_type=content_type,
        permission_status="approved",
        evidence_reference=f"test-evidence-{content_type}",
        reviewed_by="test-reviewer",
        reviewed_at_utc=datetime.now(UTC),
    )


@pytest.fixture
def persistence_environment(
    collection_environment,
    tmp_path,
):
    database_path = tmp_path / "worldscope_test.db"

    article_repository = ArticleRepository(database_path)
    retention_repository = ContentRetentionPermissionRepository(
        database_path
    )

    service = collection_environment["service"]

    collection_environment["source"].store_excerpt = True
    collection_environment["source"].retention_mode = "permitted_excerpt"

    persistent_service = APICollectionService(
        source_registry=service.source_registry,
        policy_validator=service.policy_validator,
        http_client=service.http_client,
        robots_checker=service.robots_checker,
        article_repository=article_repository,
        retention_repository=retention_repository,
    )

    collection_environment["service"] = persistent_service
    collection_environment["article_repository"] = article_repository
    collection_environment["retention_repository"] = retention_repository

    return collection_environment



def test_missing_metadata_permission_prevents_persistence(
    persistence_environment,
):
    service = persistence_environment["service"]
    repository = persistence_environment["article_repository"]
    endpoint = persistence_environment["endpoint"]

    service.collect_endpoint(endpoint)

    assert repository.get_article_count() == 0


def test_metadata_approval_allows_persistence(
    persistence_environment,
):
    service = persistence_environment["service"]
    repository = persistence_environment["article_repository"]
    retention = persistence_environment["retention_repository"]
    endpoint = persistence_environment["endpoint"]

    retention.save_permission(
        approved_permission("example_news", "metadata")
    )

    service.collect_endpoint(endpoint)

    assert repository.get_article_count() == 1

    stored = repository.get_articles_by_source("example_news")[0]
    assert stored["title"] == "Global Technology Update"
    assert stored["full_text"] is None


def test_summary_is_not_saved_without_excerpt_permission(
    persistence_environment,
):
    service = persistence_environment["service"]
    repository = persistence_environment["article_repository"]
    retention = persistence_environment["retention_repository"]

    retention.save_permission(
        approved_permission("example_news", "metadata")
    )

    service.collect_endpoint(persistence_environment["endpoint"])

    stored = repository.get_articles_by_source("example_news")[0]

    assert stored["summary"] is None


def test_summary_is_saved_with_excerpt_permission(
    persistence_environment,
):
    service = persistence_environment["service"]
    repository = persistence_environment["article_repository"]
    retention = persistence_environment["retention_repository"]

    retention.save_permission(
        approved_permission("example_news", "metadata")
    )
    retention.save_permission(
        approved_permission("example_news", "excerpt")
    )

    service.collect_endpoint(persistence_environment["endpoint"])

    stored = repository.get_articles_by_source("example_news")[0]

    assert stored["summary"] == "A technology update."
    assert stored["full_text"] is None


def test_article_can_be_persisted_after_metadata_permission_is_approved(
    persistence_environment,
):
    service = persistence_environment["service"]
    repository = persistence_environment["article_repository"]
    retention = persistence_environment["retention_repository"]
    endpoint = persistence_environment["endpoint"]

    # First collection: no metadata permission.
    service.collect_endpoint(endpoint)
    assert repository.get_article_count() == 0

    # Second collection: permission is approved.
    retention.save_permission(
        approved_permission("example_news", "metadata")
    )

    service.collect_endpoint(endpoint)

    assert repository.get_article_count() == 1


def test_withdrawn_metadata_permission_blocks_future_persistence(
    persistence_environment,
):
    service = persistence_environment["service"]
    repository = persistence_environment["article_repository"]
    retention = persistence_environment["retention_repository"]
    endpoint = persistence_environment["endpoint"]

    retention.save_permission(
        approved_permission("example_news", "metadata")
    )

    service.collect_endpoint(endpoint)
    assert repository.get_article_count() == 1

    # Append a newer rejected permission record.
    retention.save_permission(
        ContentRetentionPermission(
            source_id="example_news",
            content_type="metadata",
            permission_status="rejected",
            notes="Permission withdrawn for this test.",
        )
    )

    # Use a fresh service to simulate a future collection session.
    original_service = persistence_environment["service"]

    fresh_service = APICollectionService(
        source_registry=original_service.source_registry,
        policy_validator=original_service.policy_validator,
        http_client=original_service.http_client,
        robots_checker=original_service.robots_checker,
        article_repository=repository,
        retention_repository=retention,
    )

    fresh_service.collect_endpoint(endpoint)

    # The existing article remains, but no new article is saved.
    assert repository.get_article_count() == 1


def test_duplicate_article_is_not_inserted_twice(
    persistence_environment,
):
    service = persistence_environment["service"]
    repository = persistence_environment["article_repository"]
    retention = persistence_environment["retention_repository"]
    endpoint = persistence_environment["endpoint"]

    retention.save_permission(
        approved_permission("example_news", "metadata")
    )

    service.collect_endpoint(endpoint)
    service.collect_endpoint(endpoint)

    assert repository.get_article_count() == 1


def test_api_collector_never_persists_full_text(
    persistence_environment,
):
    service = persistence_environment["service"]
    repository = persistence_environment["article_repository"]
    retention = persistence_environment["retention_repository"]

    retention.save_permission(
        approved_permission("example_news", "metadata")
    )
    retention.save_permission(
        approved_permission("example_news", "excerpt")
    )
    retention.save_permission(
        approved_permission("example_news", "full_text")
    )

    service.collect_endpoint(persistence_environment["endpoint"])

    stored = repository.get_articles_by_source("example_news")[0]

    assert stored["full_text"] is None
