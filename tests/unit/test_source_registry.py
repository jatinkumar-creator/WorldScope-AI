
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


def test_list_sources_returns_all_registered_sources():
    registry = SourceRegistry()

    first = NewsSource(
        source_id="news_one",
        name="News One",
        base_url="https://one.example.com",
        country="IN",
        languages=["en"],
    )
    second = NewsSource(
        source_id="news_two",
        name="News Two",
        base_url="https://two.example.com",
        country="US",
        languages=["en"],
    )

    registry.add_sources([first, second])

    assert registry.list_sources() == [first, second]


def test_list_enabled_sources_returns_only_approved_enabled_sources():
    registry = SourceRegistry()

    approved_enabled = NewsSource(
        source_id="approved_news",
        name="Approved News",
        base_url="https://approved.example.com",
        country="IN",
        languages=["en"],
        enabled=True,
        permission_status="approved",
    )

    disabled_source = NewsSource(
        source_id="disabled_news",
        name="Disabled News",
        base_url="https://disabled.example.com",
        country="IN",
        languages=["en"],
        enabled=False,
        permission_status="approved",
    )

    pending_source = NewsSource(
        source_id="pending_news",
        name="Pending News",
        base_url="https://pending.example.com",
        country="IN",
        languages=["en"],
        enabled=False,
        permission_status="pending_review",
    )

    registry.add_sources([
        approved_enabled,
        disabled_source,
        pending_source,
    ])

    assert registry.list_enabled_sources() == [approved_enabled]


def test_remove_source():
    registry = SourceRegistry()
    source = NewsSource(
        source_id="remove_news",
        name="Remove News",
        base_url="https://remove.example.com",
        country="IN",
        languages=["en"],
    )

    registry.add_source(source)
    registry.remove_source("remove_news")

    assert registry.count() == 0


def test_get_unknown_source_raises_key_error():
    registry = SourceRegistry()

    with pytest.raises(KeyError, match="was not found"):
        registry.get_source("unknown_news")


def test_remove_unknown_source_raises_key_error():
    registry = SourceRegistry()

    with pytest.raises(KeyError, match="was not found"):
        registry.remove_source("unknown_news")


def test_add_sources_registers_multiple_sources():
    registry = SourceRegistry()

    first = NewsSource(
        source_id="bulk_one",
        name="Bulk One",
        base_url="https://bulk-one.example.com",
        country="IN",
        languages=["en"],
    )
    second = NewsSource(
        source_id="bulk_two",
        name="Bulk Two",
        base_url="https://bulk-two.example.com",
        country="US",
        languages=["en"],
    )

    registry.add_sources([first, second])

    assert registry.count() == 2
    assert registry.get_source("bulk_one") is first
    assert registry.get_source("bulk_two") is second


def test_add_sources_is_atomic_when_duplicate_exists(approved_source):
    registry = SourceRegistry()

    existing = approved_source
    registry.add_source(existing)

    new_source = NewsSource(
        source_id="new_news",
        name="New News",
        base_url="https://new.example.com",
        country="IN",
        languages=["en"],
    )

    with pytest.raises(ValueError, match="already exists"):
        registry.add_sources([new_source, existing])

    assert registry.count() == 1
    assert registry.get_source("test_news") is existing


def test_full_text_storage_allowed_with_approved_permission():
    source = NewsSource(
        source_id="approved_full_text",
        name="Approved Full Text",
        base_url="https://fulltext.example.com",
        country="IN",
        languages=["en"],
        retention_mode="full_text_permitted",
        store_full_text=True,
        permission_status="approved",
    )

    assert source.store_full_text is True
