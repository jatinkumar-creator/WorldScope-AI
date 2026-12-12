
from unittest.mock import Mock, patch

import pytest

from worldscope.ingestion.robots_checker import RobotsChecker


@pytest.fixture
def checker():
    return RobotsChecker()


def test_allowed_url(checker):
    mock_parser = Mock()
    mock_parser.mtime.return_value = 100
    mock_parser.can_fetch.return_value = True

    with patch(
        "worldscope.ingestion.robots_checker.RobotFileParser",
        return_value=mock_parser,
    ):
        decision = checker.check(
            "https://example.com",
            "https://example.com/news",
            "WorldScopeBot",
        )

    assert decision.allowed is True
    assert decision.status == "allowed"


def test_disallowed_url(checker):
    mock_parser = Mock()
    mock_parser.mtime.return_value = 100
    mock_parser.can_fetch.return_value = False

    with patch(
        "worldscope.ingestion.robots_checker.RobotFileParser",
        return_value=mock_parser,
    ):
        decision = checker.check(
            "https://example.com",
            "https://example.com/private",
            "WorldScopeBot",
        )

    assert decision.allowed is False
    assert decision.status == "disallowed"


def test_unavailable_robots_file(checker):
    mock_parser = Mock()
    mock_parser.mtime.return_value = 0

    with patch(
        "worldscope.ingestion.robots_checker.RobotFileParser",
        return_value=mock_parser,
    ):
        decision = checker.check(
            "https://example.com",
            "https://example.com/news",
            "WorldScopeBot",
        )

    assert decision.allowed is False
    assert decision.status == "unavailable"


def test_empty_user_agent_is_rejected(checker):
    with pytest.raises(ValueError):
        checker.check(
            "https://example.com",
            "https://example.com/news",
            "",
        )


def test_different_website_is_rejected(checker):
    with pytest.raises(ValueError):
        checker.check(
            "https://example.com",
            "https://another.com/news",
            "WorldScopeBot",
        )
