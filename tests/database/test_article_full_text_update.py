
from datetime import UTC, datetime

import pytest

from worldscope.database.article_models import StoredArticle
from worldscope.database.article_repository import ArticleRepository


@pytest.fixture
def repository(tmp_path):
    """Create an isolated temporary article database."""
    return ArticleRepository(tmp_path / "test_articles.db")


@pytest.fixture
def stored_article():
    """Create a sample article for testing."""
    return StoredArticle(
        source_id="test_source",
        title="Test Article",
        article_url="https://example.com/news/test",
        normalized_url="https://example.com/news/test",
        published_at_utc=datetime.now(UTC),
        author="Test Author",
        summary="Original RSS summary",
        collected_at_utc=datetime.now(UTC),
    )


def test_update_full_text_for_existing_article(
    repository,
    stored_article,
):
    """Update full text without changing existing metadata."""

    article_id = repository.save_article(stored_article)

    result = repository.update_article_full_text(
        normalized_url=stored_article.normalized_url,
        full_text="This is the complete article content.",
    )

    saved_article = repository.get_article(article_id)

    assert result is True
    assert saved_article["full_text"] == (
        "This is the complete article content."
    )
    assert saved_article["title"] == "Test Article"
    assert saved_article["summary"] == "Original RSS summary"
    assert saved_article["author"] == "Test Author"


def test_update_full_text_returns_false_for_missing_article(
    repository,
):
    """Return False when the normalized URL does not exist."""

    result = repository.update_article_full_text(
        normalized_url="https://example.com/missing",
        full_text="Some article content.",
    )

    assert result is False


@pytest.mark.parametrize(
    "normalized_url, full_text",
    [
        ("", "Article content"),
        ("   ", "Article content"),
        ("https://example.com/article", ""),
        ("https://example.com/article", "   "),
    ],
)
def test_update_full_text_rejects_empty_values(
    repository,
    normalized_url,
    full_text,
):
    """Reject empty URL or article content."""

    with pytest.raises(ValueError):
        repository.update_article_full_text(
            normalized_url=normalized_url,
            full_text=full_text,
        )


@pytest.mark.parametrize(
    "normalized_url, full_text",
    [
        (None, "Article content"),
        ("https://example.com/article", None),
        (123, "Article content"),
        ("https://example.com/article", 123),
    ],
)
def test_update_full_text_rejects_invalid_types(
    repository,
    normalized_url,
    full_text,
):
    """Reject values that are not strings."""

    with pytest.raises(TypeError):
        repository.update_article_full_text(
            normalized_url=normalized_url,
            full_text=full_text,
        )
