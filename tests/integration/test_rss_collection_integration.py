
import pytest

from worldscope.ingestion.access_policy import SourcePolicyValidator
from worldscope.ingestion.models import NewsSource
from worldscope.ingestion.rss.collection_service import (
    CollectionPolicyError,
    FeedCollectionError,
    RSSCollectionService,
)
from worldscope.ingestion.rss.feed_fetcher import SecureRSSFeedFetcher
from worldscope.ingestion.rss.feed_registry import RSSFeedRegistry
from worldscope.ingestion.rss.models import RSSFeed
from worldscope.ingestion.source_registry import SourceRegistry

RSS_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
    <channel>
        <title>Example News</title>
        <link>https://example.com</link>
        <description>Example news feed</description>
        <item>
            <title>Global Technology Update</title>
            <link>https://example.com/article-1</link>
            <description>A technology news update.</description>
        </item>
        <item>
            <title>Global Economy Update</title>
            <link>https://example.com/article-2</link>
            <description>An economy news update.</description>
        </item>
    </channel>
</rss>
"""


@pytest.fixture
def rss_collection_environment(monkeypatch):
    """Build the real RSS collection pipeline without external networking."""

    source_registry = SourceRegistry()
    feed_registry = RSSFeedRegistry()

    source = NewsSource(
        source_id="example-news",
        name="Example News",
        base_url="https://example.com",
        country="Global",
        languages=["en"],
        collection_method="rss",
        enabled=True,
        permission_status="approved",
        robots_review_status="approved",
        terms_review_status="approved",
    )

    feed = RSSFeed(
        source_id="example-news",
        feed_url="https://example.com/rss.xml",
        enabled=True,
        feed_id="example-feed",
    )

    source_registry.add_source(source)
    feed_registry.add_feed(feed)

    fetcher = SecureRSSFeedFetcher()

    # Replace only the external network operation.
    monkeypatch.setattr(
        fetcher,
        "fetch_content",
        lambda feed_url: RSS_XML,
    )

    service = RSSCollectionService(
        feed_registry=feed_registry,
        source_registry=source_registry,
        policy_validator=SourcePolicyValidator(),
        fetcher=fetcher,
    )

    return {
        "service": service,
        "feed": feed,
        "fetcher": fetcher,
        "source": source,
    }


def test_rss_collection_end_to_end(rss_collection_environment):
    """Collect and parse articles from an approved RSS publisher."""

    service = rss_collection_environment["service"]

    articles = service.collect_feed("example-feed")

    assert len(articles) == 2

    assert articles[0].source_id == "example-news"
    assert articles[0].title == "Global Technology Update"
    assert (
        articles[0].article_url
        == "https://example.com/article-1"
    )

    assert articles[1].title == "Global Economy Update"


def test_rss_collection_rejects_unapproved_publisher(
    rss_collection_environment,
):
    """Reject a publisher whose permission is not approved."""

    source = rss_collection_environment["source"]
    source.permission_status = "pending_review"

    service = rss_collection_environment["service"]

    with pytest.raises(CollectionPolicyError):
        service.collect_feed("example-feed")


def test_rss_collection_rejects_unapproved_robots_review(
    rss_collection_environment,
):
    """Reject a publisher whose robots review is pending."""

    source = rss_collection_environment["source"]
    source.robots_review_status = "pending_review"

    service = rss_collection_environment["service"]

    with pytest.raises(CollectionPolicyError):
        service.collect_feed("example-feed")


def test_rss_collection_rejects_unapproved_terms_review(
    rss_collection_environment,
):
    """Reject a publisher whose terms review is pending."""

    source = rss_collection_environment["source"]
    source.terms_review_status = "pending_review"

    service = rss_collection_environment["service"]

    with pytest.raises(CollectionPolicyError):
        service.collect_feed("example-feed")



def test_rss_collection_rejects_disabled_feed(
    rss_collection_environment,
):
    """Reject a disabled feed before attempting collection."""

    feed_registry = rss_collection_environment["service"].feed_registry

    disabled_feed = RSSFeed(
        source_id="example-news",
        feed_url="https://example.com/disabled-rss.xml",
        enabled=False,
        feed_id="disabled-feed",
    )

    feed_registry.add_feed(disabled_feed)

    service = rss_collection_environment["service"]

    with pytest.raises(FeedCollectionError):
        service.collect_feed("disabled-feed")

