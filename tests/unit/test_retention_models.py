
from datetime import UTC, datetime

import pytest

from worldscope.ingestion.retention_models import (
    ContentRetentionPermission,
)


@pytest.fixture
def approved_permission():
    return ContentRetentionPermission(
        source_id="example-news",
        content_type="full_text",
        permission_status="approved",
        evidence_reference="agreement:example-news:001",
        reviewed_by="retention-reviewer",
        reviewed_at_utc=datetime(2026, 12, 1, tzinfo=UTC),
        expires_at_utc=datetime(2027, 12, 1, tzinfo=UTC),
    )


def test_create_pending_permission():
    permission = ContentRetentionPermission(
        source_id="example-news",
        content_type="metadata",
    )

    assert permission.permission_status == "pending_review"


def test_approved_permission_requires_evidence():
    with pytest.raises(ValueError, match="evidence reference"):
        ContentRetentionPermission(
            source_id="example-news",
            content_type="full_text",
            permission_status="approved",
            reviewed_by="reviewer",
            reviewed_at_utc=datetime.now(UTC),
        )


def test_approved_permission_requires_reviewer():
    with pytest.raises(ValueError, match="reviewer"):
        ContentRetentionPermission(
            source_id="example-news",
            content_type="full_text",
            permission_status="approved",
            evidence_reference="agreement:001",
            reviewed_at_utc=datetime.now(UTC),
        )


def test_approved_permission_requires_review_timestamp():
    with pytest.raises(ValueError, match="review timestamp"):
        ContentRetentionPermission(
            source_id="example-news",
            content_type="full_text",
            permission_status="approved",
            evidence_reference="agreement:001",
            reviewed_by="reviewer",
        )


def test_invalid_content_type_rejected():
    with pytest.raises(ValueError, match="content type"):
        ContentRetentionPermission(
            source_id="example-news",
            content_type="video",
        )


def test_invalid_permission_status_rejected():
    with pytest.raises(ValueError, match="permission status"):
        ContentRetentionPermission(
            source_id="example-news",
            content_type="metadata",
            permission_status="active",
        )


def test_expired_permission_is_not_valid(approved_permission):
    timestamp = datetime(2028, 1, 1, tzinfo=UTC)

    assert approved_permission.is_valid_at(timestamp) is False


def test_current_approved_permission_is_valid(approved_permission):
    timestamp = datetime(2026, 12, 15, tzinfo=UTC)

    assert approved_permission.is_valid_at(timestamp) is True


def test_pending_permission_is_not_valid():
    permission = ContentRetentionPermission(
        source_id="example-news",
        content_type="excerpt",
    )

    assert permission.is_valid_at(datetime.now(UTC)) is False


def test_permission_expiry_must_follow_review_date():
    with pytest.raises(ValueError, match="after the review timestamp"):
        ContentRetentionPermission(
            source_id="example-news",
            content_type="full_text",
            permission_status="approved",
            evidence_reference="agreement:001",
            reviewed_by="reviewer",
            reviewed_at_utc=datetime(2026, 12, 15, tzinfo=UTC),
            expires_at_utc=datetime(2026, 12, 14, tzinfo=UTC),
        )


def test_naive_review_timestamp_rejected():
    with pytest.raises(ValueError, match="timezone-aware"):
        ContentRetentionPermission(
            source_id="example-news",
            content_type="metadata",
            reviewed_at_utc=datetime(2026, 12, 15),
        )


def test_permission_is_immutable(approved_permission):
    with pytest.raises(AttributeError):
        approved_permission.permission_status = "rejected"
