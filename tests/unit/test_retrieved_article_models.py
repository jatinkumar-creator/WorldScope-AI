
from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta, timezone

import pytest

from worldscope.ingestion.article.models import (
    RetrievedArticleContent,
)


@pytest.fixture
def retrieved_article():
    return RetrievedArticleContent(
        source_id="test-publisher",
        article_url="https://example.com/article",
        final_url="https://example.com/article",
        title="Test Article",
        content="This is extracted article content.",
        content_type="text/html",
        retrieved_at_utc=datetime.now(UTC),
    )


def test_retrieved_article_creation(retrieved_article):
    """Verify that a valid article content object can be created."""

    assert retrieved_article.source_id == "test-publisher"
    assert retrieved_article.title == "Test Article"
    assert retrieved_article.content == (
        "This is extracted article content."
    )
    assert retrieved_article.content_type == "text/html"


@pytest.mark.parametrize(
    "field_name",
    [
        "source_id",
        "article_url",
        "final_url",
        "title",
        "content",
        "content_type",
    ],
)
def test_retrieved_article_rejects_empty_required_fields(field_name):
    """Reject empty required string fields."""

    values = {
        "source_id": "test-publisher",
        "article_url": "https://example.com/article",
        "final_url": "https://example.com/article",
        "title": "Test Article",
        "content": "Article content.",
        "content_type": "text/html",
        "retrieved_at_utc": datetime.now(UTC),
    }

    values[field_name] = ""

    with pytest.raises(ValueError, match=field_name):
        RetrievedArticleContent(**values)


def test_retrieved_article_rejects_naive_timestamp():
    """Reject timestamps without timezone information."""

    with pytest.raises(ValueError, match="timezone-aware"):
        RetrievedArticleContent(
            source_id="test-publisher",
            article_url="https://example.com/article",
            final_url="https://example.com/article",
            title="Test Article",
            content="Article content.",
            content_type="text/html",
            retrieved_at_utc=datetime(2026, 12, 15, 10, 0, 0),
        )



def test_retrieved_article_converts_timestamp_to_utc():
    """Convert timezone-aware timestamps to UTC."""

    local_timezone = timezone(timedelta(hours=5, minutes=30))

    local_timestamp = datetime(
        2026,
        12,
        15,
        15,
        30,
        tzinfo=local_timezone,
    )

    article = RetrievedArticleContent(
        source_id="test-publisher",
        article_url="https://example.com/article",
        final_url="https://example.com/article",
        title="Test Article",
        content="Article content.",
        content_type="text/html",
        retrieved_at_utc=local_timestamp,
    )

    assert article.retrieved_at_utc.tzinfo == UTC
    assert article.retrieved_at_utc.hour == 10
    assert article.retrieved_at_utc.minute == 0



def test_retrieved_article_is_immutable(retrieved_article):
    """Verify that article content cannot be modified."""

    with pytest.raises(FrozenInstanceError):
        retrieved_article.title = "Modified title"



@pytest.mark.parametrize(
    "field_name",
    ["article_url", "final_url"],
)
@pytest.mark.parametrize(
    "invalid_url",
    [
        "not-a-url",
        "ftp://example.com/article",
        "https://user:password@example.com/article",
    ],
)
def test_retrieved_article_rejects_invalid_urls(
    retrieved_article,
    field_name,
    invalid_url,
):
    values = {
        "source_id": retrieved_article.source_id,
        "article_url": retrieved_article.article_url,
        "final_url": retrieved_article.final_url,
        "title": retrieved_article.title,
        "content": retrieved_article.content,
        "content_type": retrieved_article.content_type,
        "retrieved_at_utc": retrieved_article.retrieved_at_utc,
    }

    values[field_name] = invalid_url

    with pytest.raises(ValueError):
        RetrievedArticleContent(**values)


def test_retrieved_article_rejects_invalid_content_type(retrieved_article):
    values = {
        "source_id": retrieved_article.source_id,
        "article_url": retrieved_article.article_url,
        "final_url": retrieved_article.final_url,
        "title": retrieved_article.title,
        "content": retrieved_article.content,
        "content_type": "invalid-content-type",
        "retrieved_at_utc": retrieved_article.retrieved_at_utc,
    }

    with pytest.raises(ValueError, match="MIME type"):
        RetrievedArticleContent(**values)
