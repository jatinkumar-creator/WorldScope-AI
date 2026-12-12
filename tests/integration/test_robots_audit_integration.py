
from io import BytesIO
from unittest.mock import patch
from urllib.error import URLError

from worldscope.database.robots_audit_repository import (
    RobotsAuditRepository,
)
from worldscope.ingestion.robots_checker import RobotsChecker


def test_successful_robots_check_is_saved_to_database(tmp_path):
    """Verify successful robots.txt checks are persisted in SQLite."""

    # Arrange: create an isolated temporary database
    database_path = tmp_path / "integration_test.db"
    repository = RobotsAuditRepository(database_path)

    # Simulate a successful robots.txt HTTP response
    response = BytesIO(b"User-agent: *\nAllow: /\n")
    response.status = 200
    response.geturl = lambda: "https://example.com/robots.txt"

    # Act: connect RobotsChecker to the repository
    with patch(
        "worldscope.ingestion.robots_checker.build_opener"
    ) as mock_build_opener:
        mock_build_opener.return_value.open.return_value = response

        checker = RobotsChecker(audit_repository=repository)

        decision = checker.check(
            website_url="https://example.com",
            target_url="https://example.com/news",
            source_id="integration-example",
        )

    # Assert: verify the decision and saved audit record
    history = repository.get_audit_history("integration-example")

    assert decision.allowed is True
    assert decision.status == "allowed"
    assert decision.audit_record is not None

    assert len(history) == 1
    assert history[0]["source_id"] == "integration-example"
    assert history[0]["http_status"] == 200
    assert history[0]["robots_url"] == "https://example.com/robots.txt"
    assert len(history[0]["content_sha256"]) == 64


def test_failed_robots_fetch_is_saved_to_database(tmp_path):
    """Verify failed robots.txt fetches are persisted in SQLite."""

    # Arrange: create an isolated temporary database
    database_path = tmp_path / "failed_fetch_test.db"
    repository = RobotsAuditRepository(database_path)

    # Act: simulate a network failure
    with patch(
        "worldscope.ingestion.robots_checker.build_opener"
    ) as mock_build_opener:
        mock_build_opener.return_value.open.side_effect = URLError(
            "Simulated network failure"
        )

        checker = RobotsChecker(audit_repository=repository)

        decision = checker.check(
            website_url="https://example.com",
            target_url="https://example.com/news",
            source_id="integration-failed-example",
        )

    # Assert: verify failure and persisted audit record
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


def test_multiple_robots_checks_are_saved_in_history(tmp_path):
    """Verify multiple checks are stored and returned newest first."""

    repository = RobotsAuditRepository(
        tmp_path / "multiple_checks_test.db"
    )

    checker = RobotsChecker(audit_repository=repository)

    def create_response():
        response = BytesIO(b"User-agent: *\nAllow: /\n")
        response.status = 200
        response.geturl = lambda: "https://example.com/robots.txt"
        return response

    with patch(
        "worldscope.ingestion.robots_checker.build_opener"
    ) as mock_build_opener:
        mock_build_opener.return_value.open.side_effect = [
            create_response(),
            create_response(),
        ]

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
