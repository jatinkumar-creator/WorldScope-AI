
from io import BytesIO
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.request import Request

import pytest

from worldscope.ingestion.robots_checker import (
    RobotsChecker,
    SameOriginRedirectHandler,
)


@pytest.fixture
def checker():
    return RobotsChecker()


def mock_response(
    content,
    url="https://example.com/robots.txt",
):
    response = BytesIO(content.encode("utf-8"))
    response.status = 200
    response.geturl = lambda: url
    return response


def test_allowed_url(checker):
    content = "User-agent: *\nAllow: /\n"

    with patch(
        "worldscope.ingestion.robots_checker.build_opener"
    ) as mock_build_opener:
        mock_build_opener.return_value.open.return_value = (
            mock_response(content)
        )

        decision = checker.check(
            "https://example.com",
            "https://example.com/news",
        )

    assert decision.allowed is True
    assert decision.status == "allowed"


def test_disallowed_url(checker):
    content = "User-agent: *\nDisallow: /private\n"

    with patch(
        "worldscope.ingestion.robots_checker.build_opener"
    ) as mock_build_opener:
        mock_build_opener.return_value.open.return_value = (
            mock_response(content)
        )

        decision = checker.check(
            "https://example.com",
            "https://example.com/private",
        )

    assert decision.allowed is False
    assert decision.status == "disallowed"


def test_http_error_blocks_access(checker):
    error = HTTPError(
        "https://example.com/robots.txt",
        404,
        "Not Found",
        {},
        None,
    )

    with patch(
        "worldscope.ingestion.robots_checker.build_opener"
    ) as mock_build_opener:
        mock_build_opener.return_value.open.side_effect = error

        decision = checker.check(
            "https://example.com",
            "https://example.com/news",
        )

    assert decision.allowed is False
    assert decision.status == "http_error"


def test_network_error_blocks_access(checker):
    with patch(
        "worldscope.ingestion.robots_checker.build_opener"
    ) as mock_build_opener:
        mock_build_opener.return_value.open.side_effect = (
            URLError("Connection failed")
        )

        decision = checker.check(
            "https://example.com",
            "https://example.com/news",
        )

    assert decision.allowed is False
    assert decision.status == "unavailable"


def test_different_website_is_rejected(checker):
    with pytest.raises(ValueError):
        checker.check(
            "https://example.com",
            "https://another.com/news",
        )


def test_empty_target_url_is_rejected(checker):
    with pytest.raises(ValueError):
        checker.check(
            "https://example.com",
            "",
        )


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
        301,
        "Moved Permanently",
        {},
        "https://example.com/new-robots.txt",
    )

    assert result is not None
    assert result.full_url == "https://example.com/new-robots.txt"


def test_redirect_rejection_blocks_access(checker):
    error = HTTPError(
        "https://example.com/robots.txt",
        302,
        "Found",
        {},
        None,
    )

    with patch(
        "worldscope.ingestion.robots_checker.build_opener"
    ) as mock_build_opener:
        mock_build_opener.return_value.open.side_effect = error

        decision = checker.check(
            "https://example.com",
            "https://example.com/news",
        )

    assert decision.allowed is False
    assert decision.status == "redirect_rejected"


def test_custom_timeout_is_supported():
    checker = RobotsChecker(timeout=5)

    assert checker.timeout == 5


def test_invalid_timeout_is_rejected():
    with pytest.raises(ValueError):
        RobotsChecker(timeout=0)


def test_invalid_user_agent_is_rejected():
    with pytest.raises(ValueError):
        RobotsChecker(user_agent="")


def test_different_origin_redirect_is_rejected_by_handler():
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


def test_cache_reuses_rules_for_repeated_requests():
    checker = RobotsChecker(cache_ttl_seconds=3600)
    content = "User-agent: *\nAllow: /\n"

    with patch(
        "worldscope.ingestion.robots_checker.build_opener"
    ) as mock_build_opener:
        mock_build_opener.return_value.open.side_effect = (
            lambda *args, **kwargs: mock_response(content)
        )

        first = checker.check(
            "https://example.com",
            "https://example.com/news",
        )

        second = checker.check(
            "https://example.com",
            "https://example.com/sports",
        )

    assert first.allowed is True
    assert second.allowed is True
    assert mock_build_opener.return_value.open.call_count == 1


def test_expired_cache_is_refreshed():
    checker = RobotsChecker(cache_ttl_seconds=3600)
    content = "User-agent: *\nAllow: /\n"

    with patch(
        "worldscope.ingestion.robots_checker.build_opener"
    ) as mock_build_opener:
        mock_build_opener.return_value.open.side_effect = (
            lambda *args, **kwargs: mock_response(content)
        )

        first = checker.check(
            "https://example.com",
            "https://example.com/news",
        )

        origin = checker._get_origin("https://example.com")

        # Simulate an expired cache entry.
        parser, _ = checker._cache[origin]
        checker._cache[origin] = (parser, 0)

        second = checker.check(
            "https://example.com",
            "https://example.com/sports",
        )

    assert first.allowed is True
    assert second.allowed is True
    assert mock_build_opener.return_value.open.call_count == 2


def test_failed_fetch_is_not_cached():
    checker = RobotsChecker()
    error = HTTPError(
        "https://example.com/robots.txt",
        404,
        "Not Found",
        {},
        None,
    )

    with patch(
        "worldscope.ingestion.robots_checker.build_opener"
    ) as mock_build_opener:
        mock_build_opener.return_value.open.side_effect = [
            error,
            error,
        ]

        first = checker.check(
            "https://example.com",
            "https://example.com/news",
        )

        second = checker.check(
            "https://example.com",
            "https://example.com/news",
        )

    assert first.status == "http_error"
    assert second.status == "http_error"
    assert mock_build_opener.return_value.open.call_count == 2


def test_invalid_cache_ttl_is_rejected():
    with pytest.raises(ValueError):
        RobotsChecker(cache_ttl_seconds=0)
