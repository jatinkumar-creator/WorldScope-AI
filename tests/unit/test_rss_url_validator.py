
import pytest

from worldscope.ingestion.rss.url_validator import validate_feed_url


@pytest.mark.parametrize(
    "feed_url",
    [
        "https://example.com/rss.xml",
        "http://example.com/feed",
        "https://news.example.com/atom.xml",
    ],
)
def test_valid_feed_urls_are_accepted(feed_url):
    assert validate_feed_url(feed_url) == feed_url


def test_feed_url_with_surrounding_whitespace_is_trimmed():
    result = validate_feed_url("  https://example.com/rss.xml  ")

    assert result == "https://example.com/rss.xml"


@pytest.mark.parametrize(
    "feed_url",
    [
        "",
        "   ",
    ],
)
def test_empty_feed_urls_are_rejected(feed_url):
    with pytest.raises(ValueError, match="empty"):
        validate_feed_url(feed_url)


def test_non_string_feed_url_is_rejected():
    with pytest.raises(TypeError, match="string"):
        validate_feed_url(123)


@pytest.mark.parametrize(
    "feed_url",
    [
        "ftp://example.com/feed.xml",
        "file:///etc/passwd",
        "javascript:alert(1)",
    ],
)
def test_unsupported_url_schemes_are_rejected(feed_url):
    with pytest.raises(ValueError, match="HTTP or HTTPS"):
        validate_feed_url(feed_url)


@pytest.mark.parametrize(
    "feed_url",
    [
        "/rss.xml",
        "https:///rss.xml",
        "https://",
    ],
)
def test_urls_without_hostname_are_rejected(feed_url):
    with pytest.raises(ValueError, match="hostname"):
        validate_feed_url(feed_url)


@pytest.mark.parametrize(
    "feed_url",
    [
        "https://user:password@example.com/rss.xml",
        "https://user@example.com/rss.xml",
    ],
)
def test_urls_containing_credentials_are_rejected(feed_url):
    with pytest.raises(ValueError, match="credentials"):
        validate_feed_url(feed_url)


@pytest.mark.parametrize(
    "feed_url",
    [
        "https://example.com:abc/rss.xml",
        "https://example.com:99999/rss.xml",
    ],
)
def test_invalid_ports_are_rejected(feed_url):
    with pytest.raises(ValueError, match="malformed|invalid port"):
        validate_feed_url(feed_url)


def test_url_with_whitespace_inside_is_rejected():
    with pytest.raises(ValueError, match="whitespace"):
        validate_feed_url("https://example.com/my feed.xml")


def test_malformed_url_is_rejected():
    with pytest.raises(ValueError, match="malformed"):
        validate_feed_url("https://[invalid-host/rss.xml")
