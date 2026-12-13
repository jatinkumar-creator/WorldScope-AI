
import pytest

from worldscope.ingestion.models import NewsSource
from worldscope.ingestion.source_registry import SourceRegistry


@pytest.fixture
def approved_source():
    return NewsSource(
        source_id="test_news",
        name="Test News",
        base_url="https://example.com",
        country="IN",
        languages=["EN", "HI"],
        collection_method="rss",
        enabled=True,
        permission_status="approved",
    )


def test_create_news_source(approved_source):
    assert approved_source.source_id == "test_news"
    assert approved_source.country == "IN"
    assert approved_source.languages == ["en", "hi"]


def test_add_source_to_registry(approved_source):
    registry = SourceRegistry()

    registry.add_source(approved_source)

    assert registry.count() == 1


def test_get_source(approved_source):
    registry = SourceRegistry()
    registry.add_source(approved_source)

    source = registry.get_source("test_news")

    assert source.name == "Test News"


def test_duplicate_source_rejected(approved_source):
    registry = SourceRegistry()

    registry.add_source(approved_source)

    with pytest.raises(ValueError):
        registry.add_source(approved_source)


def test_unapproved_source_cannot_be_enabled():
    with pytest.raises(ValueError):
        NewsSource(
            source_id="unapproved_news",
            name="Unapproved News",
            base_url="https://example.com",
            country="IN",
            languages=["en"],
            enabled=True,
            permission_status="pending_review",
        )


def test_invalid_url_rejected():
    with pytest.raises(ValueError):
        NewsSource(
            source_id="invalid_news",
            name="Invalid News",
            base_url="not-a-valid-url",
            country="IN",
            languages=["en"],
        )


def test_metadata_only_is_default():
    source = NewsSource(
        source_id="metadata_news",
        name="Metadata News",
        base_url="https://example.com",
        country="IN",
        languages=["en"],
    )

    assert source.retention_mode == "metadata_only"
    assert source.store_full_text is False


def test_full_text_requires_approval():
    with pytest.raises(ValueError):
        NewsSource(
            source_id="full_text_news",
            name="Full Text News",
            base_url="https://example.com",
            country="IN",
            languages=["en"],
            retention_mode="full_text_permitted",
            store_full_text=True,
            permission_status="pending_review",
        )


def test_excerpt_storage_is_disabled_by_default():
    source = NewsSource(
        source_id="excerpt_news",
        name="Excerpt News",
        base_url="https://example.com",
        country="IN",
        languages=["en"],
    )

    assert source.store_excerpt is False


def test_excerpt_storage_requires_permitted_excerpt_mode():
    with pytest.raises(ValueError, match="permitted_excerpt"):
        NewsSource(
            source_id="invalid_excerpt",
            name="Invalid Excerpt",
            base_url="https://example.com",
            country="IN",
            languages=["en"],
            retention_mode="metadata_only",
            store_excerpt=True,
            permission_status="approved",
        )


def test_excerpt_storage_requires_approved_permission():
    with pytest.raises(ValueError, match="approved permission"):
        NewsSource(
            source_id="pending_excerpt",
            name="Pending Excerpt",
            base_url="https://example.com",
            country="IN",
            languages=["en"],
            retention_mode="permitted_excerpt",
            store_excerpt=True,
            permission_status="pending_review",
        )


def test_excerpt_storage_allowed_with_approved_permission():
    source = NewsSource(
        source_id="approved_excerpt",
        name="Approved Excerpt",
        base_url="https://example.com",
        country="IN",
        languages=["en"],
        retention_mode="permitted_excerpt",
        store_excerpt=True,
        permission_status="approved",
    )

    assert source.store_excerpt is True
