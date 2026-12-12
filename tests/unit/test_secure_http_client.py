
import pytest

from worldscope.ingestion.rss.secure_http_client import (
    DEFAULT_USER_AGENT,
    SecureHTTPConfig,
)


def test_default_configuration():
    config = SecureHTTPConfig()

    assert config.user_agent == DEFAULT_USER_AGENT
    assert config.connect_timeout_seconds == 5
    assert config.read_timeout_seconds == 10
    assert config.max_response_bytes == 2 * 1024 * 1024
    assert config.max_redirects == 3


def test_custom_configuration():
    config = SecureHTTPConfig(
        user_agent="WorldScopeTestBot/1.0",
        connect_timeout_seconds=8,
        read_timeout_seconds=15,
        max_response_bytes=1024 * 1024,
        max_redirects=5,
    )

    assert config.user_agent == "WorldScopeTestBot/1.0"
    assert config.connect_timeout_seconds == 8
    assert config.read_timeout_seconds == 15
    assert config.max_response_bytes == 1024 * 1024
    assert config.max_redirects == 5


def test_empty_user_agent_is_rejected():
    with pytest.raises(ValueError, match="User agent"):
        SecureHTTPConfig(user_agent=" ")


@pytest.mark.parametrize(
    "timeout",
    [0, -1, 1.5, True, "5"],
)
def test_invalid_connect_timeout_is_rejected(timeout):
    with pytest.raises(ValueError, match="Connect timeout"):
        SecureHTTPConfig(connect_timeout_seconds=timeout)


@pytest.mark.parametrize(
    "timeout",
    [0, -1, 1.5, True, "10"],
)
def test_invalid_read_timeout_is_rejected(timeout):
    with pytest.raises(ValueError, match="Read timeout"):
        SecureHTTPConfig(read_timeout_seconds=timeout)


@pytest.mark.parametrize(
    "size",
    [0, -1, 1.5, True, "1024"],
)
def test_invalid_response_size_is_rejected(size):
    with pytest.raises(ValueError, match="response size"):
        SecureHTTPConfig(max_response_bytes=size)


@pytest.mark.parametrize(
    "redirects",
    [-1, 1.5, True, "3"],
)
def test_invalid_redirect_limit_is_rejected(redirects):
    with pytest.raises(ValueError, match="redirects"):
        SecureHTTPConfig(max_redirects=redirects)


def test_zero_redirects_are_allowed():
    config = SecureHTTPConfig(max_redirects=0)

    assert config.max_redirects == 0


def test_configuration_is_immutable():
    config = SecureHTTPConfig()

    with pytest.raises(AttributeError):
        config.max_redirects = 10
