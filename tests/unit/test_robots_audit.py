
from datetime import UTC, datetime, timezone

import pytest

from worldscope.ingestion.robots_audit import (
    RobotsAuditRecord,
    create_audit_timestamp,
)


def create_valid_record(**overrides):
    data = {
        "source_id": "example_news",
        "robots_url": "https://example.com/robots.txt",
        "checked_at_utc": datetime.now(UTC),
        "http_status": 200,
        "content_sha256": "a" * 64,
    }
    data.update(overrides)
    return RobotsAuditRecord(**data)


def test_valid_audit_record():
    record = create_valid_record()

    assert record.source_id == "example_news"
    assert record.http_status == 200
    assert record.review_status == "pending_review"


def test_review_status_can_be_approved():
    record = create_valid_record(review_status="approved")

    assert record.review_status == "approved"


def test_invalid_review_status_is_rejected():
    with pytest.raises(ValueError, match="Invalid robots review status"):
        create_valid_record(review_status="unknown")


def test_empty_source_id_is_rejected():
    with pytest.raises(ValueError, match="Source ID"):
        create_valid_record(source_id=" ")


def test_empty_robots_url_is_rejected():
    with pytest.raises(ValueError, match="Robots URL"):
        create_valid_record(robots_url=" ")


def test_naive_timestamp_is_rejected():
    with pytest.raises(ValueError, match="timezone-aware"):
        create_valid_record(
            checked_at_utc=datetime(2026, 12, 12)
        )


def test_non_utc_timestamp_is_rejected():
    from datetime import timedelta

    non_utc = timezone(timedelta(hours=5, minutes=30))

    with pytest.raises(ValueError, match="must use UTC"):
        create_valid_record(
            checked_at_utc=datetime(2026, 12, 12, tzinfo=non_utc)
        )


def test_invalid_http_status_is_rejected():
    with pytest.raises(ValueError, match="Invalid HTTP status"):
        create_valid_record(http_status=99)


def test_invalid_sha256_length_is_rejected():
    with pytest.raises(ValueError, match="64 characters"):
        create_valid_record(content_sha256="abc")


def test_invalid_sha256_characters_are_rejected():
    with pytest.raises(ValueError, match="hexadecimal"):
        create_valid_record(content_sha256="z" * 64)


def test_audit_record_is_immutable():
    record = create_valid_record()

    with pytest.raises(AttributeError):
        record.source_id = "another_source"


def test_create_audit_timestamp_returns_utc():
    timestamp = create_audit_timestamp()

    assert timestamp.tzinfo is not None
    assert timestamp.utcoffset().total_seconds() == 0
