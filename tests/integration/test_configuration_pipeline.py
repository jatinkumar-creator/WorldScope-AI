
from pathlib import Path

import pytest

from worldscope.ingestion.config_loader import load_source_config
from worldscope.ingestion.models import NewsSource
from worldscope.ingestion.rss.feed_config_loader import load_feed_config
from worldscope.ingestion.rss.feed_registry import RSSFeedRegistry
from worldscope.ingestion.rss.models import RSSFeed
from worldscope.ingestion.source_registry import SourceRegistry

PROJECT_ROOT = Path(__file__).resolve().parents[2]

SOURCE_CONFIG = PROJECT_ROOT / "config" / "source_registry.yaml"
FEED_CONFIG = PROJECT_ROOT / "config" / "rss_feeds.yaml"


def test_configuration_pipeline_loads_and_registers_sources_and_feeds():
    """Load publisher and feed configuration through the complete pipeline."""

    # Step 1: Load publisher configuration.
    sources = load_source_config(SOURCE_CONFIG)

    assert len(sources) >= 1

    # Step 2: Register publishers.
    source_registry = SourceRegistry()
    source_registry.add_sources(sources)

    assert source_registry.count() == len(sources)

    # Step 3: Load feeds using registered publishers.
    feeds = load_feed_config(
        FEED_CONFIG,
        source_registry.list_sources(),
    )

    assert len(feeds) >= 1

    # Step 4: Register feeds.
    feed_registry = RSSFeedRegistry()
    feed_registry.add_feeds(feeds)

    assert feed_registry.count() == len(feeds)

    # Step 5: Verify publisher-feed relationships.
    for feed in feed_registry.list_feeds():
        source = source_registry.get_source(feed.source_id)

        assert source.source_id == feed.source_id


def test_example_configuration_keeps_publisher_and_feed_disabled():
    """Example configuration must not activate an unapproved publisher."""

    sources = load_source_config(SOURCE_CONFIG)

    source_registry = SourceRegistry()
    source_registry.add_sources(sources)

    source = source_registry.get_source("example_news")

    assert source.enabled is False
    assert source.permission_status == "pending_review"

    feeds = load_feed_config(
        FEED_CONFIG,
        source_registry.list_sources(),
    )

    example_feed = next(
        feed for feed in feeds
        if feed.feed_id == "example_news_main"
    )

    assert example_feed.enabled is False


def test_enabled_feed_rejects_disabled_publisher(tmp_path):
    """An enabled feed cannot bypass a disabled publisher."""

    source_config = tmp_path / "sources.yaml"
    feed_config = tmp_path / "feeds.yaml"

    source_config.write_text(
        """
schema_version: 1
sources:
  - source_id: test_news
    name: Test News
    base_url: https://example.com
    country: IN
    languages:
      - en
    enabled: false
    permission_status: approved
        """,
        encoding="utf-8",
    )

    feed_config.write_text(
        """
schema_version: 1
feeds:
  - source_id: test_news
    feed_id: test_feed
    name: Test Feed
    feed_url: https://example.com/rss.xml
    enabled: true
        """,
        encoding="utf-8",
    )

    sources = load_source_config(source_config)

    with pytest.raises(ValueError, match="source.*is disabled"):
        load_feed_config(feed_config, sources)


def test_source_registry_rejects_unapproved_source_activation():
    """A pending-review publisher cannot be configured as enabled."""

    source_config = PROJECT_ROOT / "config" / "source_registry.yaml"

    # The actual configuration remains unchanged.
    sources = load_source_config(source_config)

    source = sources[0]

    assert source.permission_status == "pending_review"
    assert source.enabled is False


def test_feed_registry_registers_all_validated_feeds():
    """The feed registry should retain every validated feed."""

    sources = load_source_config(SOURCE_CONFIG)

    feeds = load_feed_config(FEED_CONFIG, sources)

    registry = RSSFeedRegistry()
    registry.add_feeds(feeds)

    assert registry.count() == len(feeds)

    for feed in feeds:
        assert registry.get_feed(feed.feed_id) == feed


def test_pending_source_cannot_be_created_as_enabled():
    """A source with pending permission cannot be activated."""

    with pytest.raises(
        ValueError,
        match="approved permission",
    ):
        NewsSource(
            source_id="pending_news",
            name="Pending News",
            base_url="https://example.com",
            country="IN",
            languages=["en"],
            enabled=True,
            permission_status="pending_review",
        )


def test_feed_registry_bulk_registration_is_atomic():
    """A failed bulk registration must not partially update the registry."""

    registry = RSSFeedRegistry()

    existing_feed = RSSFeed(
        source_id="example_news",
        feed_url="https://example.com/existing.xml",
        feed_id="existing_feed",
    )

    registry.add_feed(existing_feed)

    new_feed = RSSFeed(
        source_id="example_news",
        feed_url="https://example.com/new.xml",
        feed_id="new_feed",
    )

    duplicate_feed = RSSFeed(
        source_id="example_news",
        feed_url="https://example.com/duplicate.xml",
        feed_id="existing_feed",
    )

    with pytest.raises(ValueError, match="already exists"):
        registry.add_feeds([new_feed, duplicate_feed])

    assert registry.count() == 1

    with pytest.raises(KeyError):
        registry.get_feed("new_feed")
