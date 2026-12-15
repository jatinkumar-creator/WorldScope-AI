
from unittest.mock import patch

from worldscope.database.robots_audit_repository import (
    RobotsAuditRepository,
)
from worldscope.ingestion.robots_checker import RobotsChecker
from worldscope.ingestion.secure_http.client import (
    SecureHTTPError,
    SecureHTTPResponse,
)


def create_robots_response():
    """Create a successful mock robots.txt response."""

    return SecureHTTPResponse(
        content=b"User-agent: *\nAllow: /\n",
        status_code=200,
        content_type="text/plain",
        final_url="https://example.com/robots.txt",
    )


def test_successful_robots_check_is_saved_to_database(tmp_path):
    """Verify successful robots.txt checks are persisted in SQLite."""

    database_path = tmp_path / "integration_test.db"
    repository = RobotsAuditRepository(database_path)

    checker = RobotsChecker(audit_repository=repository)

    with patch.object(
        checker.http_client,
        "fetch_response",
        return_value=create_robots_response(),
    ) as mock_fetch:
        decision = checker.check(
            website_url="https://example.com",
            target_url="https://example.com/news",
            source_id="integration-example",
        )

    history = repository.get_audit_history("integration-example")

    assert decision.allowed is True
    assert decision.status == "allowed"
    assert decision.audit_record is not None

    assert len(history) == 1
    assert history[0]["source_id"] == "integration-example"
    assert history[0]["http_status"] == 200
    assert history[0]["robots_url"] == "https://example.com/robots.txt"
    assert len(history[0]["content_sha256"]) == 64

    mock_fetch.assert_called_once()


def test_failed_robots_fetch_is_saved_to_database(tmp_path):
    """Verify failed robots.txt fetches are persisted in SQLite."""

    database_path = tmp_path / "failed_fetch_test.db"
    repository = RobotsAuditRepository(database_path)

    checker = RobotsChecker(audit_repository=repository)

    with patch.object(
        checker.http_client,
        "fetch_response",
        side_effect=SecureHTTPError("Simulated network failure"),
    ) as mock_fetch:
        decision = checker.check(
            website_url="https://example.com",
            target_url="https://example.com/news",
            source_id="integration-failed-example",
        )

    history = repository.get_audit_history(
        "integration-failed-example"
    )

    assert decision.allowed is False
    assert decision.status == "unavailable"
    assert decision.audit_record is not None

    assert len(history) == 1
    assert history[0]["source_id"] == "integration-failed-example"
    assert history[0]["http_status"] is None
    assert history[0]["content_sha256"] is None

    mock_fetch.assert_called_once()


def test_multiple_robots_checks_are_saved_in_history(tmp_path):
    """Verify multiple checks are stored and returned newest first."""

    repository = RobotsAuditRepository(
        tmp_path / "multiple_checks_test.db"
    )

    checker = RobotsChecker(audit_repository=repository)

    with patch.object(
        checker.http_client,
        "fetch_response",
        return_value=create_robots_response(),
    ) as mock_fetch:
        first_decision = checker.check(
            website_url="https://example.com",
            target_url="https://example.com/news",
            source_id="multiple-checks-example",
        )

        second_decision = checker.check(
            website_url="https://example.com",
            target_url="https://example.com/reports",
            source_id="multiple-checks-example",
        )

    history = repository.get_audit_history(
        "multiple-checks-example"
    )

    assert first_decision.allowed is True
    assert second_decision.allowed is True

    assert len(history) == 2

    assert all(
        record["source_id"] == "multiple-checks-example"
        for record in history
    )

    assert history[0]["id"] > history[1]["id"]
    assert all(record["http_status"] == 200 for record in history)

    # The second check should use the cached robots.txt response.
    mock_fetch.assert_called_once()
