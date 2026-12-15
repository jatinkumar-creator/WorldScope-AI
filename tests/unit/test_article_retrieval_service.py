import sqlite3
from datetime import UTC, datetime, timedelta

import pytest

from worldscope.database.article_models import StoredArticle
from worldscope.database.article_repository import ArticleRepository
from worldscope.database.content_retention_repository import (
    ContentRetentionPermissionRepository,
)
from worldscope.ingestion.access_policy import SourcePolicyValidator
from worldscope.ingestion.article.content_extractor import (
    ArticleContentExtractor,
    ContentExtractionError,
)
from worldscope.ingestion.article.retrieval_service import (
    ArticleRetrievalService,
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
    SecureHTTPError,
    SecureHTTPResponse,
)
from worldscope.ingestion.secure_http.connection import SecureHTTPConfig
from worldscope.ingestion.source_registry import SourceRegistry

SOURCE_ID = "example-news"
ARTICLE_URL = "https://example.com/news/story"


@pytest.fixture
def source():
    """Create a source approved for full-text retrieval."""

    return NewsSource(
        source_id=SOURCE_ID,
        name="Example News",
        base_url="https://example.com",
        country="IN",
        languages=["en"],
        enabled=True,
        permission_status="approved",
        robots_review_status="approved",
        terms_review_status="approved",
        retention_mode="full_text_permitted",
        store_full_text=True,
    )


@pytest.fixture
def repositories(tmp_path):
    """Create isolated article and retention databases."""

    article_repository = ArticleRepository(tmp_path / "articles.db")

    retention_repository = ContentRetentionPermissionRepository(
        tmp_path / "retention.db"
    )

    return article_repository, retention_repository


@pytest.fixture
def service(source, repositories, monkeypatch):
    """Build the retrieval service without external network requests."""

    article_repository, retention_repository = repositories

    source_registry = SourceRegistry()
    source_registry.add_source(source)

    robots_checker = RobotsChecker()

    # Replace robots network checks with an approved test decision.
    monkeypatch.setattr(
        robots_checker,
        "check",
        lambda *args, **kwargs: RobotsDecision(
            allowed=True,
            status="allowed",
            reason="Allowed by test robots policy.",
        ),
    )

    http_client = SecureHTTPClient(
        config=SecureHTTPConfig(
            same_origin_redirects_only=True,
        )
    )

    service_instance = ArticleRetrievalService(
        source_registry=source_registry,
        policy_validator=SourcePolicyValidator(),
        retention_repository=retention_repository,
        robots_checker=robots_checker,
        article_repository=article_repository,
        content_extractor=ArticleContentExtractor(),
        http_client=http_client,
    )

    return service_instance


def approve_full_text_retention(repository):
    """Save an approved full-text retention permission."""

    permission = ContentRetentionPermission(
        source_id=SOURCE_ID,
        content_type="full_text",
        permission_status="approved",
        evidence_reference="https://example.com/permission",
        reviewed_by="test-reviewer",
        reviewed_at_utc=datetime.now(UTC) - timedelta(minutes=5),
        expires_at_utc=datetime.now(UTC) + timedelta(days=30),
    )

    repository.save_permission(permission)


def save_existing_article(repository):
    """Create the existing article record required by retrieval."""

    article = StoredArticle(
        source_id=SOURCE_ID,
        title="Original article title",
        article_url=ARTICLE_URL,
        normalized_url=ARTICLE_URL,
        summary="Original RSS summary.",
        full_text=None,
        collected_at_utc=datetime.now(UTC),
    )

    return repository.save_article(article)


def mock_http_response(service, monkeypatch, content, content_type):
    """Return a controlled successful HTTP response."""

    response = SecureHTTPResponse(
        content=content,
        status_code=200,
        content_type=content_type,
        final_url=ARTICLE_URL,
    )

    monkeypatch.setattr(
        service.http_client,
        "fetch_response",
        lambda url: response,
    )

    return response


def test_successful_html_retrieval_updates_existing_article(
    service,
    repositories,
    monkeypatch,
):
    """Retrieve HTML and update only the existing article full text."""

    article_repository, retention_repository = repositories

    article_id = save_existing_article(article_repository)
    approve_full_text_retention(retention_repository)

    html = b"""
    <html>
        <head>
            <title>Example News Article</title>
        </head>
        <body>
            <article>
                <h1>Important News</h1>
                <p>This is the complete article content.</p>
                <p>The second paragraph contains more details.</p>
            </article>
        </body>
    </html>
    """

    mock_http_response(
        service,
        monkeypatch,
        html,
        "text/html; charset=utf-8",
    )

    result = service.retrieve(SOURCE_ID, ARTICLE_URL)

    saved_article = article_repository.get_article(article_id)

    assert result.status == "retrieved"
    assert result.final_url == ARTICLE_URL
    assert result.content_type == "text/html; charset=utf-8"
    assert result.retrieved_at_utc is not None

    assert "Important News" in saved_article["full_text"]
    assert "complete article content" in saved_article["full_text"]
    assert saved_article["summary"] == "Original RSS summary."
    assert saved_article["title"] == "Original article title"


def test_successful_plain_text_retrieval(
    service,
    repositories,
    monkeypatch,
):
    """Retrieve and persist a plain-text article."""

    article_repository, retention_repository = repositories

    article_id = save_existing_article(article_repository)
    approve_full_text_retention(retention_repository)

    content = b"Plain-text article content for WorldScope AI."

    mock_http_response(
        service,
        monkeypatch,
        content,
        "text/plain; charset=utf-8",
    )

    result = service.retrieve(SOURCE_ID, ARTICLE_URL)

    saved_article = article_repository.get_article(article_id)

    assert result.status == "retrieved"
    assert saved_article["full_text"] == "Plain-text article content for WorldScope AI."


def test_unregistered_source_is_rejected(
    service,
):
    """Do not retrieve articles from an unknown source."""

    result = service.retrieve(
        "unknown-source",
        ARTICLE_URL,
    )

    assert result.status == "source_rejected"


def test_missing_retention_permission_denies_retrieval(
    service,
    repositories,
):
    """Do not fetch an article without approved retention permission."""

    article_repository, _ = repositories

    save_existing_article(article_repository)

    result = service.retrieve(SOURCE_ID, ARTICLE_URL)

    assert result.status == "retention_denied"


def test_robots_disallowed_prevents_article_fetch(
    service,
    repositories,
    monkeypatch,
):
    """Do not fetch an article disallowed by robots.txt."""

    article_repository, retention_repository = repositories

    save_existing_article(article_repository)
    approve_full_text_retention(retention_repository)

    monkeypatch.setattr(
        service.robots_checker,
        "check",
        lambda *args, **kwargs: RobotsDecision(
            allowed=False,
            status="disallowed",
            reason="Article access is disallowed.",
        ),
    )

    def unexpected_fetch(url):
        pytest.fail("HTTP fetch should not occur after robots denial.")

    monkeypatch.setattr(
        service.http_client,
        "fetch_response",
        unexpected_fetch,
    )

    result = service.retrieve(SOURCE_ID, ARTICLE_URL)

    assert result.status == "robots_disallowed"


def test_secure_http_failure_returns_fetch_failed(
    service,
    repositories,
    monkeypatch,
):
    """Handle secure HTTP retrieval failures."""

    _, retention_repository = repositories

    approve_full_text_retention(retention_repository)

    def failed_fetch(url):
        raise SecureHTTPError("Simulated connection failure.")

    monkeypatch.setattr(
        service.http_client,
        "fetch_response",
        failed_fetch,
    )

    result = service.retrieve(SOURCE_ID, ARTICLE_URL)

    assert result.status == "fetch_failed"


def test_cross_origin_final_url_is_rejected(
    service,
    repositories,
    monkeypatch,
):
    """Reject a final response URL from another origin."""

    _, retention_repository = repositories

    approve_full_text_retention(retention_repository)

    response = SecureHTTPResponse(
        content=b"Untrusted content.",
        status_code=200,
        content_type="text/plain",
        final_url="https://another-example.com/story",
    )

    monkeypatch.setattr(
        service.http_client,
        "fetch_response",
        lambda url: response,
    )

    result = service.retrieve(SOURCE_ID, ARTICLE_URL)

    assert result.status == "response_rejected"


def test_unsupported_content_type_is_rejected(
    service,
    repositories,
    monkeypatch,
):
    """Reject unsupported formats such as PDF in this initial version."""

    _, retention_repository = repositories

    approve_full_text_retention(retention_repository)

    mock_http_response(
        service,
        monkeypatch,
        b"%PDF-1.7",
        "application/pdf",
    )

    result = service.retrieve(SOURCE_ID, ARTICLE_URL)

    assert result.status == "unsupported_content"


def test_html_extraction_failure_returns_extraction_failed(
    service,
    repositories,
    monkeypatch,
):
    """Handle HTML extraction errors without saving content."""

    article_repository, retention_repository = repositories

    article_id = save_existing_article(article_repository)
    approve_full_text_retention(retention_repository)

    mock_http_response(
        service,
        monkeypatch,
        b"<html><body>Invalid article</body></html>",
        "text/html",
    )

    def failed_extraction(content):
        raise ContentExtractionError("Simulated extraction failure.")

    monkeypatch.setattr(
        service.content_extractor,
        "extract",
        failed_extraction,
    )

    result = service.retrieve(SOURCE_ID, ARTICLE_URL)

    saved_article = article_repository.get_article(article_id)

    assert result.status == "extraction_failed"
    assert saved_article["full_text"] is None


def test_retention_revocation_before_persistence_prevents_save(
    service,
    repositories,
    monkeypatch,
):
    """Recheck retention permission immediately before persistence."""

    article_repository, retention_repository = repositories

    article_id = save_existing_article(article_repository)
    approve_full_text_retention(retention_repository)

    mock_http_response(
        service,
        monkeypatch,
        b"Article content.",
        "text/plain",
    )

    permission_checks = iter([True, False])

    monkeypatch.setattr(
        retention_repository,
        "is_retention_allowed",
        lambda *args, **kwargs: next(permission_checks),
    )

    result = service.retrieve(SOURCE_ID, ARTICLE_URL)

    saved_article = article_repository.get_article(article_id)

    assert result.status == "retention_denied"
    assert saved_article["full_text"] is None


def test_missing_existing_article_returns_persistence_failed(
    service,
    repositories,
    monkeypatch,
):
    """Do not create a new article during full-text retrieval."""

    _, retention_repository = repositories

    approve_full_text_retention(retention_repository)

    mock_http_response(
        service,
        monkeypatch,
        b"Article content.",
        "text/plain",
    )

    result = service.retrieve(SOURCE_ID, ARTICLE_URL)

    assert result.status == "persistence_failed"
    assert "No existing article record" in result.reason


def test_invalid_article_url_is_rejected(service):
    """Reject article URLs containing credentials."""

    with pytest.raises(ValueError, match="credentials"):
        service.retrieve(
            SOURCE_ID,
            "https://user:password@example.com/news/story",
        )


def test_source_policy_rejection_prevents_fetch(
    source,
    repositories,
    monkeypatch,
):
    """A source without approved terms review must be rejected."""

    article_repository, retention_repository = repositories

    source.terms_review_status = "pending_review"

    registry = SourceRegistry()
    registry.add_source(source)

    robots_checker = RobotsChecker()

    http_client = SecureHTTPClient(
        config=SecureHTTPConfig(
            same_origin_redirects_only=True,
        )
    )

    service_instance = ArticleRetrievalService(
        source_registry=registry,
        policy_validator=SourcePolicyValidator(),
        retention_repository=retention_repository,
        robots_checker=robots_checker,
        article_repository=article_repository,
        http_client=http_client,
    )

    result = service_instance.retrieve(SOURCE_ID, ARTICLE_URL)

    assert result.status == "source_rejected"


def test_sqlite_persistence_error_returns_persistence_failed(
    service,
    repositories,
    monkeypatch,
):
    """Convert SQLite persistence errors into a retrieval failure result."""

    article_repository, retention_repository = repositories

    save_existing_article(article_repository)
    approve_full_text_retention(retention_repository)

    mock_http_response(
        service,
        monkeypatch,
        b"Article content for SQLite failure testing.",
        "text/plain",
    )

    def failed_persistence(normalized_url, full_text):
        raise sqlite3.OperationalError("Simulated database failure.")

    monkeypatch.setattr(
        article_repository,
        "update_article_full_text",
        failed_persistence,
    )

    result = service.retrieve(SOURCE_ID, ARTICLE_URL)

    assert result.status == "persistence_failed"
    assert "Simulated database failure" in result.reason
    assert result.final_url == ARTICLE_URL
    assert result.retrieved_at_utc is not None
