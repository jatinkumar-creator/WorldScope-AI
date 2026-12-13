
import pytest

from worldscope.ingestion.rss.feed_registry import RSSFeedRegistry
from worldscope.ingestion.rss.models import RSSFeed


def create_feed(
    feed_id="example_news_main",
    enabled=False,
):
    """Create a sample RSS feed for testing."""

    return RSSFeed(
        source_id="example_news",
        feed_url="https://example.com/rss.xml",
        enabled=enabled,
        feed_id=feed_id,
        name="Example News Main Feed",
        format="rss",
        category="general",
        country="IN",
        languages=["en", "hi"],
        tags=["example"],
    )


def test_registry_initially_empty():
    registry = RSSFeedRegistry()

    assert registry.count() == 0
    assert registry.list_feeds() == []


def test_add_feed():
    registry = RSSFeedRegistry()
    feed = create_feed()

    registry.add_feed(feed)

    assert registry.count() == 1
    assert registry.get_feed(feed.feed_id) == feed


def test_add_feed_rejects_invalid_object():
    registry = RSSFeedRegistry()

    with pytest.raises(TypeError):
        registry.add_feed("not-a-feed")


def test_add_feed_rejects_duplicate_id():
    registry = RSSFeedRegistry()
    feed = create_feed()

    registry.add_feed(feed)

    with pytest.raises(ValueError):
        registry.add_feed(feed)


def test_add_feeds():
    registry = RSSFeedRegistry()

    feeds = [
        create_feed("feed_one"),
        create_feed("feed_two"),
    ]

    registry.add_feeds(feeds)

    assert registry.count() == 2


def test_add_feeds_rejects_duplicate_ids():
    registry = RSSFeedRegistry()

    feeds = [
        create_feed("feed_one"),
        create_feed("feed_one"),
    ]

    with pytest.raises(ValueError):
        registry.add_feeds(feeds)

    assert registry.count() == 0


def test_add_feeds_is_atomic():
    registry = RSSFeedRegistry()
    registry.add_feed(create_feed("existing_feed"))

    feeds = [
        create_feed("new_feed"),
        create_feed("existing_feed"),
    ]

    with pytest.raises(ValueError):
        registry.add_feeds(feeds)

    assert registry.count() == 1
    assert registry.get_feed("existing_feed")


def test_get_feed_rejects_unknown_id():
    registry = RSSFeedRegistry()

    with pytest.raises(KeyError):
        registry.get_feed("unknown_feed")


def test_get_feed_rejects_empty_id():
    registry = RSSFeedRegistry()

    with pytest.raises(ValueError):
        registry.get_feed("")


def test_list_feeds():
    registry = RSSFeedRegistry()

    first = create_feed("feed_one")
    second = create_feed("feed_two")

    registry.add_feeds([first, second])

    assert registry.list_feeds() == [first, second]


def test_list_enabled_feeds():
    registry = RSSFeedRegistry()

    enabled_feed = create_feed("enabled_feed", enabled=True)
    disabled_feed = create_feed("disabled_feed", enabled=False)

    registry.add_feeds([enabled_feed, disabled_feed])

    assert registry.list_enabled_feeds() == [enabled_feed]


def test_remove_feed():
    registry = RSSFeedRegistry()
    feed = create_feed()

    registry.add_feed(feed)
    registry.remove_feed(feed.feed_id)

    assert registry.count() == 0


def test_remove_feed_rejects_unknown_id():
    registry = RSSFeedRegistry()

    with pytest.raises(KeyError):
        registry.remove_feed("unknown_feed")


def test_count():
    registry = RSSFeedRegistry()

    registry.add_feeds([
        create_feed("feed_one"),
        create_feed("feed_two"),
        create_feed("feed_three"),
    ])

    assert registry.count() == 3
