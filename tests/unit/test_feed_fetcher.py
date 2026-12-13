
from unittest.mock import MagicMock

import pytest

from worldscope.ingestion.rss.feed_fetcher import (
    FeedFetchError,
    SecureRSSFeedFetcher,
)
from worldscope.ingestion.rss.models import RSSFeed

SAMPLE_FEED = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
    <channel>
        <title>WorldScope Test News</title>
        <item>
            <title>Test News Article</title>
            <link>https://example.com/article-1</link>
            <description>Test article summary.</description>
            <author>Test Author</author>
            <pubDate>Sat, 12 Dec 2026 10:00:00 GMT</pubDate>
        </item>
    </channel>
</rss>
"""


def create_mock_response(
    status=200,
    content=SAMPLE_FEED,
    headers=None,
):
    response = MagicMock()
    response.status = status
    response.read.side_effect = [content, b""]
    response.close = MagicMock()

    response.getheader.side_effect = lambda name: (
        headers or {}
    ).get(name)

    return response


def create_mock_connection(response):
    connection = MagicMock()
    connection.sock = MagicMock()
    connection.getresponse.return_value = response
    return connection


def create_feed():
    return RSSFeed(
        source_id="test-source",
        feed_url="https://example.com/rss.xml",
        enabled=True,
    )


def test_fetcher_uses_default_configuration():
    fetcher = SecureRSSFeedFetcher()

    assert fetcher.config is not None


def test_fetcher_accepts_custom_configuration():
    from worldscope.ingestion.rss.secure_http_client import (
        SecureHTTPConfig,
    )

    config = SecureHTTPConfig(
        connect_timeout_seconds=8,
        read_timeout_seconds=15,
    )

    fetcher = SecureRSSFeedFetcher(config)

    assert fetcher.config is config


def test_successful_feed_content_is_returned(monkeypatch):
    response = create_mock_response()
    connection = create_mock_connection(response)

    monkeypatch.setattr(
        "worldscope.ingestion.rss.feed_fetcher.validate_feed_url",
        lambda url: url,
    )

    monkeypatch.setattr(
        "worldscope.ingestion.rss.feed_fetcher.create_pinned_connection",
        lambda url, config: connection,
    )

    fetcher = SecureRSSFeedFetcher()

    content = fetcher.fetch_content(
        "https://example.com/rss.xml"
    )

    assert content == SAMPLE_FEED
    connection.connect.assert_called_once()
    connection.request.assert_called_once()
    connection.close.assert_called_once()
    response.close.assert_called_once()


def test_read_timeout_is_applied_to_connected_socket(monkeypatch):
    response = create_mock_response()
    connection = create_mock_connection(response)

    monkeypatch.setattr(
        "worldscope.ingestion.rss.feed_fetcher.validate_feed_url",
        lambda url: url,
    )

    monkeypatch.setattr(
        "worldscope.ingestion.rss.feed_fetcher.create_pinned_connection",
        lambda url, config: connection,
    )

    fetcher = SecureRSSFeedFetcher()

    fetcher.fetch_content("https://example.com/rss.xml")

    connection.sock.settimeout.assert_called_once_with(
        fetcher.config.read_timeout_seconds
    )


def test_redirect_is_followed_after_validation(monkeypatch):
    redirect_response = create_mock_response(
        status=302,
        content=b"",
        headers={"Location": "/news.xml"},
    )

    success_response = create_mock_response()

    first_connection = create_mock_connection(redirect_response)
    second_connection = create_mock_connection(success_response)

    connections = iter([first_connection, second_connection])
    validated_urls = []

    def validate_url(url):
        validated_urls.append(url)
        return url

    monkeypatch.setattr(
        "worldscope.ingestion.rss.feed_fetcher.validate_feed_url",
        validate_url,
    )

    monkeypatch.setattr(
        "worldscope.ingestion.rss.feed_fetcher.create_pinned_connection",
        lambda url, config: next(connections),
    )

    fetcher = SecureRSSFeedFetcher()

    content = fetcher.fetch_content(
        "https://example.com/rss.xml"
    )

    assert content == SAMPLE_FEED
    assert validated_urls == [
        "https://example.com/rss.xml",
        "https://example.com/news.xml",
    ]
    first_connection.close.assert_called_once()
    second_connection.close.assert_called_once()


def test_redirect_without_location_is_rejected(monkeypatch):
    response = create_mock_response(
        status=302,
        content=b"",
    )
    connection = create_mock_connection(response)

    monkeypatch.setattr(
        "worldscope.ingestion.rss.feed_fetcher.validate_feed_url",
        lambda url: url,
    )

    monkeypatch.setattr(
        "worldscope.ingestion.rss.feed_fetcher.create_pinned_connection",
        lambda url, config: connection,
    )

    fetcher = SecureRSSFeedFetcher()

    with pytest.raises(FeedFetchError, match="Location"):
        fetcher.fetch_content("https://example.com/rss.xml")

    connection.close.assert_called_once()


def test_redirect_limit_is_enforced(monkeypatch):
    response = create_mock_response(
        status=302,
        content=b"",
        headers={"Location": "/next.xml"},
    )
    connection = create_mock_connection(response)

    from worldscope.ingestion.rss.secure_http_client import (
        SecureHTTPConfig,
    )

    config = SecureHTTPConfig(max_redirects=0)

    monkeypatch.setattr(
        "worldscope.ingestion.rss.feed_fetcher.validate_feed_url",
        lambda url: url,
    )

    monkeypatch.setattr(
        "worldscope.ingestion.rss.feed_fetcher.create_pinned_connection",
        lambda url, config: connection,
    )

    fetcher = SecureRSSFeedFetcher(config)

    with pytest.raises(FeedFetchError, match="redirect limit"):
        fetcher.fetch_content("https://example.com/rss.xml")


def test_non_success_http_status_is_rejected(monkeypatch):
    response = create_mock_response(
        status=500,
        content=b"Server error",
    )
    connection = create_mock_connection(response)

    monkeypatch.setattr(
        "worldscope.ingestion.rss.feed_fetcher.validate_feed_url",
        lambda url: url,
    )

    monkeypatch.setattr(
        "worldscope.ingestion.rss.feed_fetcher.create_pinned_connection",
        lambda url, config: connection,
    )

    fetcher = SecureRSSFeedFetcher()

    with pytest.raises(FeedFetchError, match="HTTP status 500"):
        fetcher.fetch_content("https://example.com/rss.xml")


def test_invalid_content_length_is_rejected(monkeypatch):
    response = create_mock_response(
        headers={"Content-Length": "invalid"},
    )
    connection = create_mock_connection(response)

    monkeypatch.setattr(
        "worldscope.ingestion.rss.feed_fetcher.validate_feed_url",
        lambda url: url,
    )

    monkeypatch.setattr(
        "worldscope.ingestion.rss.feed_fetcher.create_pinned_connection",
        lambda url, config: connection,
    )

    fetcher = SecureRSSFeedFetcher()

    with pytest.raises(FeedFetchError, match="invalid Content-Length"):
        fetcher.fetch_content("https://example.com/rss.xml")


def test_negative_content_length_is_rejected(monkeypatch):
    response = create_mock_response(
        headers={"Content-Length": "-10"},
    )
    connection = create_mock_connection(response)

    monkeypatch.setattr(
        "worldscope.ingestion.rss.feed_fetcher.validate_feed_url",
        lambda url: url,
    )

    monkeypatch.setattr(
        "worldscope.ingestion.rss.feed_fetcher.create_pinned_connection",
        lambda url, config: connection,
    )

    fetcher = SecureRSSFeedFetcher()

    with pytest.raises(FeedFetchError, match="negative Content-Length"):
        fetcher.fetch_content("https://example.com/rss.xml")


def test_declared_oversized_response_is_rejected(monkeypatch):
    from worldscope.ingestion.rss.secure_http_client import (
        SecureHTTPConfig,
    )

    config = SecureHTTPConfig(max_response_bytes=10)

    response = create_mock_response(
        content=b"",
        headers={"Content-Length": "100"},
    )
    connection = create_mock_connection(response)

    monkeypatch.setattr(
        "worldscope.ingestion.rss.feed_fetcher.validate_feed_url",
        lambda url: url,
    )

    monkeypatch.setattr(
        "worldscope.ingestion.rss.feed_fetcher.create_pinned_connection",
        lambda url, config: connection,
    )

    fetcher = SecureRSSFeedFetcher(config)

    with pytest.raises(FeedFetchError, match="maximum allowed size"):
        fetcher.fetch_content("https://example.com/rss.xml")


def test_actual_oversized_response_is_rejected(monkeypatch):
    from worldscope.ingestion.rss.secure_http_client import (
        SecureHTTPConfig,
    )

    config = SecureHTTPConfig(max_response_bytes=10)

    response = create_mock_response(
        content=b"A" * 11,
    )
    connection = create_mock_connection(response)

    monkeypatch.setattr(
        "worldscope.ingestion.rss.feed_fetcher.validate_feed_url",
        lambda url: url,
    )

    monkeypatch.setattr(
        "worldscope.ingestion.rss.feed_fetcher.create_pinned_connection",
        lambda url, config: connection,
    )

    fetcher = SecureRSSFeedFetcher(config)

    with pytest.raises(FeedFetchError, match="maximum allowed size"):
        fetcher.fetch_content("https://example.com/rss.xml")


def test_network_error_is_wrapped(monkeypatch):
    connection = MagicMock()
    connection.sock = MagicMock()
    connection.connect.side_effect = OSError("Connection refused")

    monkeypatch.setattr(
        "worldscope.ingestion.rss.feed_fetcher.validate_feed_url",
        lambda url: url,
    )

    monkeypatch.setattr(
        "worldscope.ingestion.rss.feed_fetcher.create_pinned_connection",
        lambda url, config: connection,
    )

    fetcher = SecureRSSFeedFetcher()

    with pytest.raises(FeedFetchError, match="Unable to securely fetch"):
        fetcher.fetch_content("https://example.com/rss.xml")

    connection.close.assert_called_once()


def test_feed_content_is_parsed_into_articles():
    fetcher = SecureRSSFeedFetcher()

    articles = fetcher.parse_articles(
        SAMPLE_FEED,
        "test-source",
    )

    assert len(articles) == 1
    assert articles[0].source_id == "test-source"
    assert articles[0].title == "Test News Article"
    assert articles[0].article_url == "https://example.com/article-1"
    assert articles[0].author == "Test Author"
    assert articles[0].summary == "Test article summary."
    assert articles[0].published_at is not None


def test_empty_feed_returns_no_articles():
    fetcher = SecureRSSFeedFetcher()

    articles = fetcher.parse_articles(
        b"<rss><channel></channel></rss>",
        "test-source",
    )

    assert articles == []


def test_invalid_content_type_is_rejected():
    fetcher = SecureRSSFeedFetcher()

    with pytest.raises(TypeError, match="bytes"):
        fetcher.parse_articles(
            "not bytes",
            "test-source",
        )


def test_empty_source_id_is_rejected():
    fetcher = SecureRSSFeedFetcher()

    with pytest.raises(ValueError, match="Source ID"):
        fetcher.parse_articles(
            SAMPLE_FEED,
            " ",
        )


def test_disabled_feed_is_rejected():
    fetcher = SecureRSSFeedFetcher()

    feed = RSSFeed(
        source_id="disabled-source",
        feed_url="https://example.com/rss.xml",
        enabled=False,
    )

    with pytest.raises(FeedFetchError, match="disabled"):
        fetcher.fetch_articles(feed)


def test_invalid_feed_object_is_rejected():
    fetcher = SecureRSSFeedFetcher()

    with pytest.raises(TypeError, match="RSSFeed"):
        fetcher.fetch_articles("not a feed")
