
from unittest.mock import patch
from urllib.request import Request

import pytest

from worldscope.database.robots_audit_repository import (
    RobotsAuditRepository,
)
from worldscope.ingestion.robots_checker import (
    RobotsChecker,
    SameOriginRedirectHandler,
)
from worldscope.ingestion.secure_http.client import (
    SecureHTTPError,
    SecureHTTPResponse,
)


def mock_response(
    content,
    status=200,
    url="https://example.com/robots.txt",
):
    """Create a mock secure HTTP response."""

    return SecureHTTPResponse(
        content=content.encode("utf-8"),
        status_code=status,
        content_type="text/plain",
        final_url=url,
    )


# ---------------------------------------------------------
# Basic Robots.txt Checking Tests
# ---------------------------------------------------------


def test_allowed_url():
    checker = RobotsChecker()

    content = "User-agent: *\nAllow: /\n"

    with patch.object(
        checker.http_client,
        "fetch_response",
        return_value=mock_response(content),
    ):
        decision = checker.check(
            "https://example.com",
            "https://example.com/news",
        )

    assert decision.allowed is True
    assert decision.status == "allowed"


def test_disallowed_url():
    checker = RobotsChecker()

    content = "User-agent: *\nDisallow: /private\n"

    with patch.object(
        checker.http_client,
        "fetch_response",
        return_value=mock_response(content),
    ):
        decision = checker.check(
            "https://example.com",
            "https://example.com/private/data",
        )

    assert decision.allowed is False
    assert decision.status == "disallowed"


def test_http_error():
    checker = RobotsChecker()

    with patch.object(
        checker.http_client,
        "fetch_response",
        side_effect=SecureHTTPError(
            "Server Error",
            status_code=500,
        ),
    ):
        decision = checker.check(
            "https://example.com",
            "https://example.com/news",
        )

    assert decision.allowed is False
    assert decision.status == "http_error"


def test_network_error():
    checker = RobotsChecker()

    with patch.object(
        checker.http_client,
        "fetch_response",
        side_effect=SecureHTTPError("Connection failed"),
    ):
        decision = checker.check(
            "https://example.com",
            "https://example.com/news",
        )

    assert decision.allowed is False
    assert decision.status == "unavailable"


def test_different_website_is_rejected():
    checker = RobotsChecker()

    with pytest.raises(
        ValueError,
        match="Target URL must belong",
    ):
        checker.check(
            "https://example.com",
            "https://another.com/news",
        )


def test_empty_target_url_is_rejected():
    checker = RobotsChecker()

    with pytest.raises(
        ValueError,
        match="Target URL cannot be empty",
    ):
        checker.check(
            "https://example.com",
            "",
        )


# ---------------------------------------------------------
# Redirect Handling Tests
# ---------------------------------------------------------


def test_cross_origin_redirect_is_rejected():
    handler = SameOriginRedirectHandler()

    request = Request("https://example.com/robots.txt")

    result = handler.redirect_request(
        request,
        None,
        302,
        "Found",
        {},
        "https://another.com/robots.txt",
    )

    assert result is None


def test_same_origin_redirect_is_allowed():
    handler = SameOriginRedirectHandler()

    request = Request("https://example.com/robots.txt")

    result = handler.redirect_request(
        request,
        None,
        302,
        "Found",
        {},
        "https://example.com/security/robots.txt",
    )

    assert result is not None
    assert result.full_url == (
        "https://example.com/security/robots.txt"
    )


def test_redirect_rejection_blocks_access():
    checker = RobotsChecker()

    with patch.object(
        checker.http_client,
        "fetch_response",
        side_effect=SecureHTTPError(
            "Redirect rejected",
            status_code=302,
        ),
    ):
        decision = checker.check(
            "https://example.com",
            "https://example.com/news",
        )

    assert decision.allowed is False
    assert decision.status == "redirect_rejected"


def test_cross_scheme_redirect_is_rejected():
    handler = SameOriginRedirectHandler()

    request = Request("https://example.com/robots.txt")

    result = handler.redirect_request(
        request,
        None,
        302,
        "Found",
        {},
        "http://example.com/robots.txt",
    )

    assert result is None


# ---------------------------------------------------------
# Configuration Validation Tests
# ---------------------------------------------------------


def test_custom_timeout_is_used():
    checker = RobotsChecker(timeout=5)

    content = "User-agent: *\nAllow: /\n"

    with patch.object(
        checker.http_client,
        "fetch_response",
        return_value=mock_response(content),
    ):
        checker.check(
            "https://example.com",
            "https://example.com/news",
        )

    assert checker.http_client.config.connect_timeout_seconds == 5
    assert checker.http_client.config.read_timeout_seconds == 5
    assert checker.http_client.config.same_origin_redirects_only is True


def test_invalid_timeout_is_rejected():
    with pytest.raises(
        ValueError,
        match="Timeout must be a positive integer",
    ):
        RobotsChecker(timeout=0)


def test_invalid_user_agent_is_rejected():
    with pytest.raises(
        ValueError,
        match="User agent cannot be empty",
    ):
        RobotsChecker(user_agent=" ")


def test_invalid_cache_ttl_is_rejected():
    with pytest.raises(
        ValueError,
        match="Cache TTL must be a positive integer",
    ):
        RobotsChecker(cache_ttl_seconds=0)


# ---------------------------------------------------------
# Robots.txt Caching Tests
# ---------------------------------------------------------


def test_cache_reuses_robots_rules():
    checker = RobotsChecker()

    content = "User-agent: *\nAllow: /\n"

    with patch.object(
        checker.http_client,
        "fetch_response",
        return_value=mock_response(content),
    ) as mock_fetch_response:

        first = checker.check(
            "https://example.com",
            "https://example.com/news",
        )

        second = checker.check(
            "https://example.com",
            "https://example.com/world",
        )

    assert first.allowed is True
    assert second.allowed is True

    assert mock_fetch_response.call_count == 1


def test_expired_cache_is_refreshed():
    checker = RobotsChecker(cache_ttl_seconds=3600)

    content = "User-agent: *\nAllow: /\n"

    with patch.object(
        checker.http_client,
        "fetch_response",
        return_value=mock_response(content),
    ) as mock_fetch_response:

        first = checker.check(
            "https://example.com",
            "https://example.com/news",
        )

        origin = checker._get_origin(
            "https://example.com"
        )

        parser, _, status, content_hash, robots_url = (
            checker._cache[origin]
        )

        checker._cache[origin] = (
            parser,
            0,
            status,
            content_hash,
            robots_url,
        )

        second = checker.check(
            "https://example.com",
            "https://example.com/world",
        )

    assert first.allowed is True
    assert second.allowed is True

    assert mock_fetch_response.call_count == 2


def test_failed_fetch_is_not_cached():
    checker = RobotsChecker()

    with patch.object(
        checker.http_client,
        "fetch_response",
        side_effect=SecureHTTPError("Connection failed"),
    ) as mock_fetch_response:

        first = checker.check(
            "https://example.com",
            "https://example.com/news",
        )

        second = checker.check(
            "https://example.com",
            "https://example.com/world",
        )

    assert first.status == "unavailable"
    assert second.status == "unavailable"

    assert mock_fetch_response.call_count == 2


# ---------------------------------------------------------
# Robots Audit Record Tests
# ---------------------------------------------------------


def test_allowed_decision_contains_audit_record():
    checker = RobotsChecker()

    content = "User-agent: *\nAllow: /\n"

    with patch.object(
        checker.http_client,
        "fetch_response",
        return_value=mock_response(content),
    ):
        decision = checker.check(
            "https://example.com",
            "https://example.com/news",
            source_id="example_news",
        )

    assert decision.allowed is True
    assert decision.audit_record is not None
    assert decision.audit_record.source_id == "example_news"
    assert decision.audit_record.http_status == 200

    assert len(
        decision.audit_record.content_sha256
    ) == 64

    assert (
        decision.audit_record.robots_url
        == "https://example.com/robots.txt"
    )

    assert (
        decision.audit_record.review_status
        == "pending_review"
    )


def test_cache_hit_creates_a_new_audit_timestamp():
    checker = RobotsChecker()

    content = "User-agent: *\nAllow: /\n"

    with patch.object(
        checker.http_client,
        "fetch_response",
        return_value=mock_response(content),
    ) as mock_fetch_response:

        first_decision = checker.check(
            "https://example.com",
            "https://example.com/news",
        )

        second_decision = checker.check(
            "https://example.com",
            "https://example.com/world",
        )

    first_audit = first_decision.audit_record
    second_audit = second_decision.audit_record

    assert first_audit is not None
    assert second_audit is not None

    assert (
        first_audit.checked_at_utc
        <= second_audit.checked_at_utc
    )

    assert (
        first_audit.content_sha256
        == second_audit.content_sha256
    )

    assert mock_fetch_response.call_count == 1


def test_http_error_contains_audit_record():
    checker = RobotsChecker()

    with patch.object(
        checker.http_client,
        "fetch_response",
        side_effect=SecureHTTPError(
            "Server Error",
            status_code=500,
        ),
    ):
        decision = checker.check(
            "https://example.com",
            "https://example.com/news",
            source_id="example_news",
        )

    assert decision.allowed is False
    assert decision.status == "http_error"
    assert decision.audit_record is not None
    assert decision.audit_record.source_id == "example_news"
    assert decision.audit_record.http_status == 500
    assert decision.audit_record.content_sha256 is None


def test_redirect_rejection_contains_audit_record():
    checker = RobotsChecker()

    with patch.object(
        checker.http_client,
        "fetch_response",
        side_effect=SecureHTTPError(
            "Redirect rejected",
            status_code=302,
        ),
    ):
        decision = checker.check(
            "https://example.com",
            "https://example.com/news",
            source_id="example_news",
        )

    assert decision.allowed is False
    assert decision.status == "redirect_rejected"
    assert decision.audit_record is not None
    assert decision.audit_record.http_status == 302
    assert decision.audit_record.content_sha256 is None


def test_network_error_contains_audit_record():
    checker = RobotsChecker()

    with patch.object(
        checker.http_client,
        "fetch_response",
        side_effect=SecureHTTPError("Connection failed"),
    ):
        decision = checker.check(
            "https://example.com",
            "https://example.com/news",
            source_id="example_news",
        )

    assert decision.allowed is False
    assert decision.status == "unavailable"
    assert decision.audit_record is not None
    assert decision.audit_record.source_id == "example_news"
    assert decision.audit_record.http_status is None
    assert decision.audit_record.content_sha256 is None


# ---------------------------------------------------------
# SQLite Audit Persistence Integration Tests
# ---------------------------------------------------------


def test_robots_checker_persists_audit_record(tmp_path):
    database_path = tmp_path / "test_worldscope.db"

    repository = RobotsAuditRepository(database_path)

    checker = RobotsChecker(
        audit_repository=repository,
    )

    content = "User-agent: *\nAllow: /\n"

    with patch.object(
        checker.http_client,
        "fetch_response",
        return_value=mock_response(content),
    ):
        decision = checker.check(
            "https://example.com",
            "https://example.com/news",
            source_id="example_news",
        )

    assert decision.allowed is True
    assert decision.audit_record is not None

    history = repository.get_audit_history("example_news")

    assert len(history) == 1
    assert history[0]["source_id"] == "example_news"
    assert history[0]["http_status"] == 200

    assert history[0]["content_sha256"] == (
        decision.audit_record.content_sha256
    )


def test_robots_checker_persists_failed_fetch(tmp_path):
    database_path = tmp_path / "test_worldscope.db"

    repository = RobotsAuditRepository(database_path)

    checker = RobotsChecker(
        audit_repository=repository,
    )

    with patch.object(
        checker.http_client,
        "fetch_response",
        side_effect=SecureHTTPError("Connection failed"),
    ):
        decision = checker.check(
            "https://example.com",
            "https://example.com/news",
            source_id="example_news",
        )

    assert decision.allowed is False
    assert decision.status == "unavailable"

    history = repository.get_audit_history("example_news")

    assert len(history) == 1
    assert history[0]["http_status"] is None
    assert history[0]["content_sha256"] is None
