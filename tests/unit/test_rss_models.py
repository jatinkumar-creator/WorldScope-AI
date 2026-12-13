
from datetime import UTC, datetime

import pytest

from worldscope.ingestion.rss.models import RSSArticle, RSSFeed


def test_rss_feed_creation():
    feed = RSSFeed(
        source_id="example-news",
        feed_url="https://example.com/rss.xml",
        enabled=True,
    )

    assert feed.source_id == "example-news"
    assert feed.feed_url == "https://example.com/rss.xml"
    assert feed.enabled is True



def test_rss_feed_can_be_disabled():
    feed = RSSFeed(
        source_id="example-news",
        feed_url="https://example.com/rss.xml",
        enabled=False,
    )

    assert feed.enabled is False


def test_rss_feed_rejects_empty_source_id():
    with pytest.raises(ValueError, match="Source ID"):
        RSSFeed(
            source_id="",
            feed_url="https://example.com/rss.xml",
        )


def test_rss_feed_rejects_empty_url():
    with pytest.raises(ValueError, match="Feed URL"):
        RSSFeed(
            source_id="example-news",
            feed_url="",
        )


def test_rss_feed_rejects_invalid_enabled_value():
    with pytest.raises(TypeError, match="Enabled"):
        RSSFeed(
            source_id="example-news",
            feed_url="https://example.com/rss.xml",
            enabled="yes",
        )


def test_rss_article_creation():
    published = datetime.now(UTC)

    article = RSSArticle(
        source_id="example-news",
        title="Global economic update",
        article_url="https://example.com/news/1",
        published_at=published,
        author="News Desk",
        summary="A summary of the latest economic developments.",
    )

    assert article.source_id == "example-news"
    assert article.title == "Global economic update"
    assert article.published_at == published
    assert article.author == "News Desk"


def test_rss_article_allows_missing_optional_metadata():
    article = RSSArticle(
        source_id="example-news",
        title="Breaking news",
        article_url="https://example.com/news/2",
    )

    assert article.published_at is None
    assert article.author is None
    assert article.summary is None


def test_rss_article_rejects_empty_title():
    with pytest.raises(ValueError, match="title"):
        RSSArticle(
            source_id="example-news",
            title="",
            article_url="https://example.com/news/1",
        )


def test_rss_article_rejects_empty_url():
    with pytest.raises(ValueError, match="URL"):
        RSSArticle(
            source_id="example-news",
            title="Breaking news",
            article_url="",
        )


def test_rss_article_rejects_invalid_published_date():
    with pytest.raises(ValueError, match="datetime"):
        RSSArticle(
            source_id="example-news",
            title="Breaking news",
            article_url="https://example.com/news/1",
            published_at="2026-12-12",
        )


def test_rss_article_rejects_invalid_author():
    with pytest.raises(ValueError, match="Author"):
        RSSArticle(
            source_id="example-news",
            title="Breaking news",
            article_url="https://example.com/news/1",
            author=123,
        )


def test_rss_article_rejects_empty_source_id():
    with pytest.raises(ValueError, match="Source ID"):
        RSSArticle(
            source_id="",
            title="Breaking news",
            article_url="https://example.com/news/1",
        )
