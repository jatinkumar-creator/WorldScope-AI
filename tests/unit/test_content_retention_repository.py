
from datetime import UTC, datetime, timedelta

import pytest

from worldscope.database.content_retention_repository import (
    ContentRetentionPermissionRepository,
)
from worldscope.ingestion.retention_models import (
    ContentRetentionPermission,
)


@pytest.fixture
def repository(tmp_path):
    """Create an isolated SQLite database for each test."""

    database_path = tmp_path / "test_worldscope.db"

    return ContentRetentionPermissionRepository(database_path)


def create_permission(**overrides):
    """Create a valid approved permission for testing."""

    data = {
        "source_id": "example-news",
        "content_type": "full_text",
        "permission_status": "approved",
        "evidence_reference": "https://example.com/permission",
        "reviewed_by": "admin",
        "reviewed_at_utc": datetime.now(UTC) - timedelta(minutes=5),
        "expires_at_utc": datetime.now(UTC) + timedelta(days=30),
        "notes": "Approved for testing.",
    }

    data.update(overrides)

    return ContentRetentionPermission(**data)


def test_permission_table_is_created(repository):
    """Verify that the permission history table exists."""

    with repository._connect() as connection:
        result = connection.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            AND name = 'content_retention_permissions'
            """
        ).fetchone()

    assert result is not None


def test_repository_initialization_is_idempotent(repository):
    """Repeated initialization should not fail."""

    repository.initialize_database()
    repository.initialize_database()

    assert repository.get_permission_history(
        "example-news",
        "full_text",
    ) == []


def test_save_permission_returns_database_id(repository):
    """Saving a permission should return its generated ID."""

    permission_id = repository.save_permission(
        create_permission()
    )

    assert isinstance(permission_id, int)
    assert permission_id > 0


def test_save_and_retrieve_latest_permission(repository):
    """Verify that a saved permission can be retrieved."""

    permission = create_permission()

    repository.save_permission(permission)

    saved_permission = repository.get_latest_permission(
        "example-news",
        "full_text",
    )

    assert saved_permission == permission


def test_missing_permission_returns_none(repository):
    """A missing permission should return None."""

    result = repository.get_latest_permission(
        "unknown-source",
        "full_text",
    )

    assert result is None


def test_permission_history_is_preserved(repository):
    """New decisions must not overwrite previous records."""

    approved = create_permission()

    rejected = ContentRetentionPermission(
        source_id="example-news",
        content_type="full_text",
        permission_status="rejected",
        evidence_reference="https://example.com/review",
        reviewed_by="reviewer",
        reviewed_at_utc=datetime.now(UTC),
        notes="Permission withdrawn.",
    )

    repository.save_permission(approved)
    repository.save_permission(rejected)

    history = repository.get_permission_history(
        "example-news",
        "full_text",
    )

    assert len(history) == 2
    assert history[0].permission_status == "rejected"
    assert history[1].permission_status == "approved"


def test_latest_rejection_overrides_previous_approval(repository):
    """A later rejection must override an earlier approval."""

    repository.save_permission(create_permission())

    repository.save_permission(
        ContentRetentionPermission(
            source_id="example-news",
            content_type="full_text",
            permission_status="rejected",
        )
    )

    latest = repository.get_latest_permission(
        "example-news",
        "full_text",
    )

    assert latest.permission_status == "rejected"


def test_missing_permission_denies_retention(repository):
    """Missing permission must deny retention."""

    assert repository.is_retention_allowed(
        "example-news",
        "full_text",
    ) is False


def test_pending_permission_denies_retention(repository):
    """Pending permission must deny retention."""

    repository.save_permission(
        ContentRetentionPermission(
            source_id="example-news",
            content_type="full_text",
        )
    )

    assert repository.is_retention_allowed(
        "example-news",
        "full_text",
    ) is False


def test_rejected_permission_denies_retention(repository):
    """Rejected permission must deny retention."""

    repository.save_permission(
        ContentRetentionPermission(
            source_id="example-news",
            content_type="full_text",
            permission_status="rejected",
        )
    )

    assert repository.is_retention_allowed(
        "example-news",
        "full_text",
    ) is False


def test_approved_permission_allows_retention(repository):
    """A currently valid approval should allow retention."""

    permission = create_permission()

    repository.save_permission(permission)

    assert repository.is_retention_allowed(
        "example-news",
        "full_text",
    ) is True


def test_expired_permission_denies_retention(repository):
    """An expired approval must deny retention."""

    permission = create_permission(
        reviewed_at_utc=datetime.now(UTC) - timedelta(days=10),
        expires_at_utc=datetime.now(UTC) - timedelta(days=1),
    )

    repository.save_permission(permission)

    assert repository.is_retention_allowed(
        "example-news",
        "full_text",
    ) is False


def test_permission_is_checked_at_supplied_timestamp(repository):
    """Permission validity should use the supplied timestamp."""

    permission = create_permission(
        reviewed_at_utc=datetime(2026, 12, 1, tzinfo=UTC),
        expires_at_utc=datetime(2027, 1, 1, tzinfo=UTC),
    )

    repository.save_permission(permission)

    before_expiry = datetime(2026, 12, 15, tzinfo=UTC)
    after_expiry = datetime(2027, 1, 2, tzinfo=UTC)

    assert repository.is_retention_allowed(
        "example-news",
        "full_text",
        before_expiry,
    ) is True

    assert repository.is_retention_allowed(
        "example-news",
        "full_text",
        after_expiry,
    ) is False


def test_content_type_permissions_are_independent(repository):
    """Approval for one content type must not authorize another."""

    repository.save_permission(
        create_permission(content_type="excerpt")
    )

    assert repository.is_retention_allowed(
        "example-news",
        "excerpt",
    ) is True

    assert repository.is_retention_allowed(
        "example-news",
        "full_text",
    ) is False

    assert repository.is_retention_allowed(
        "example-news",
        "metadata",
    ) is False


def test_latest_permission_applies_only_to_its_content_type(repository):
    """A rejection for full text must not alter excerpt permission."""

    repository.save_permission(
        create_permission(content_type="excerpt")
    )

    repository.save_permission(
        ContentRetentionPermission(
            source_id="example-news",
            content_type="full_text",
            permission_status="rejected",
        )
    )

    assert repository.is_retention_allowed(
        "example-news",
        "excerpt",
    ) is True

    assert repository.is_retention_allowed(
        "example-news",
        "full_text",
    ) is False


def test_save_invalid_permission_type_raises_error(repository):
    """Only ContentRetentionPermission objects can be saved."""

    with pytest.raises(TypeError):
        repository.save_permission("invalid permission")


def test_invalid_content_type_lookup_is_rejected(repository):
    """Unsupported content types must not be queried."""

    with pytest.raises(ValueError):
        repository.get_latest_permission(
            "example-news",
            "video",
        )
