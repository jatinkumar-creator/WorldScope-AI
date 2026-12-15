from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta, timezone

import pytest

from worldscope.ingestion.article.retrieval_models import (
    RETRIEVAL_STATUSES,
    ArticleRetrievalResult,
)


@pytest.fixture
def retrieval_result():
    return ArticleRetrievalResult(
        source_id="test-publisher",
        article_url="https://example.com/article",
        status="retrieved",
        reason="Article successfully retrieved and persisted.",
        final_url="https://example.com/article",
        content_type="text/html",
        retrieved_at_utc=datetime.now(UTC),
    )


def test_create_retrieval_result(retrieval_result):
    assert retrieval_result.source_id == "test-publisher"
    assert retrieval_result.status == "retrieved"
    assert retrieval_result.content_type == "text/html"


@pytest.mark.parametrize(
    "field_name",
    ["source_id", "article_url", "status", "reason"],
)
def test_reject_empty_required_fields(field_name):
    values = {
        "source_id": "test-publisher",
        "article_url": "https://example.com/article",
        "status": "retrieved",
        "reason": "Successful retrieval.",
    }

    values[field_name] = ""

    with pytest.raises(ValueError, match=field_name):
        ArticleRetrievalResult(**values)


def test_reject_invalid_required_field_type():
    with pytest.raises(TypeError, match="source_id"):
        ArticleRetrievalResult(
            source_id=None,
            article_url="https://example.com/article",
            status="retrieved",
            reason="Successful retrieval.",
        )


def test_reject_unsupported_status():
    with pytest.raises(ValueError, match="status"):
        ArticleRetrievalResult(
            source_id="test-publisher",
            article_url="https://example.com/article",
            status="unknown",
            reason="Test.",
        )


def test_all_declared_statuses_are_available():
    assert "retrieved" in RETRIEVAL_STATUSES
    assert "retention_denied" in RETRIEVAL_STATUSES
    assert "robots_disallowed" in RETRIEVAL_STATUSES
    assert "persistence_failed" in RETRIEVAL_STATUSES


def test_optional_fields_can_be_none():
    result = ArticleRetrievalResult(
        source_id="test-publisher",
        article_url="https://example.com/article",
        status="fetch_failed",
        reason="Network unavailable.",
    )

    assert result.final_url is None
    assert result.content_type is None
    assert result.retrieved_at_utc is None


def test_retrieval_result_converts_timestamp_to_utc():
    local_timezone = timezone(timedelta(hours=5, minutes=30))

    timestamp = datetime(2026, 12, 15, 15, 30, tzinfo=local_timezone)

    result = ArticleRetrievalResult(
        source_id="test-publisher",
        article_url="https://example.com/article",
        status="retrieved",
        reason="Successful retrieval.",
        retrieved_at_utc=timestamp,
    )

    assert result.retrieved_at_utc.tzinfo == UTC
    assert result.retrieved_at_utc.hour == 10


def test_reject_naive_timestamp():
    with pytest.raises(ValueError, match="timezone-aware"):
        ArticleRetrievalResult(
            source_id="test-publisher",
            article_url="https://example.com/article",
            status="retrieved",
            reason="Successful retrieval.",
            retrieved_at_utc=datetime(2026, 12, 15, 10, 0),
        )


def test_retrieval_result_is_immutable(retrieval_result):
    with pytest.raises(FrozenInstanceError):
        retrieval_result.status = "fetch_failed"
