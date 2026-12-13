
from datetime import UTC, datetime, timedelta, timezone

import pytest

from worldscope.database.article_models import StoredArticle


def create_article(**overrides):
    """Create a valid article for testing."""

    data = {
        "source_id": "example-news",
        "title": "Example news article",
        "article_url": "https://example.com/news/story",
        "normalized_url": "https://example.com/news/story",
    }

    data.update(overrides)

    return StoredArticle(**data)


def test_stored_article_creation():
    """Create an article with required metadata."""

    article = create_article()

    assert article.source_id == "example-news"
    assert article.title == "Example news article"
    assert article.id is None


def test_stored_article_optional_fields():
    """Allow optional metadata to be missing."""

    article = create_article()

    assert article.published_at_utc is None
    assert article.author is None
    assert article.summary is None
    assert article.collected_at_utc is None


@pytest.mark.parametrize(
    "field",
    ["source_id", "title", "article_url", "normalized_url"],
)
def test_stored_article_rejects_empty_required_fields(field):
    """Reject missing required metadata."""

    with pytest.raises(ValueError):
        create_article(**{field: ""})


def test_stored_article_rejects_invalid_author():
    """Author must be a string or None."""

    with pytest.raises(TypeError, match="Author"):
        create_article(author=123)


def test_stored_article_rejects_invalid_summary():
    """Summary must be a string or None."""

    with pytest.raises(TypeError, match="Summary"):
        create_article(summary=123)


def test_stored_article_rejects_invalid_id():
    """Article ID must be an integer or None."""

    with pytest.raises(TypeError, match="Article ID"):
        create_article(id="abc")


def test_stored_article_rejects_non_positive_id():
    """Article ID must be positive."""

    with pytest.raises(ValueError, match="positive"):
        create_article(id=0)


def test_stored_article_accepts_timezone_aware_timestamps():
    """Accept valid timezone-aware timestamps."""

    timestamp = datetime.now(UTC)

    article = create_article(
        published_at_utc=timestamp,
        collected_at_utc=timestamp,
    )

    assert article.published_at_utc == timestamp
    assert article.collected_at_utc == timestamp


def test_stored_article_converts_timestamps_to_utc():
    """Convert timestamps from other time zones to UTC."""

    local_timezone = timezone(timedelta(hours=5, minutes=30))

    timestamp = datetime(
        2026, 12, 13, 18, 0,
        tzinfo=local_timezone,
    )

    article = create_article(published_at_utc=timestamp)

    assert article.published_at_utc.tzinfo == UTC
    assert article.published_at_utc.hour == 12
    assert article.published_at_utc.minute == 30


def test_stored_article_rejects_naive_timestamp():
    """Reject timestamps without timezone information."""

    timestamp = datetime(2026, 12, 13, 18, 0)

    with pytest.raises(ValueError, match="timezone-aware"):
        create_article(published_at_utc=timestamp)


def test_stored_article_is_immutable():
    """Prevent accidental changes after object creation."""

    article = create_article()

    with pytest.raises(AttributeError):
        article.title = "Modified title"
