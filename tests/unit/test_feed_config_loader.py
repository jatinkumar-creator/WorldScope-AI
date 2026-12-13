
import pytest

from worldscope.ingestion.models import NewsSource
from worldscope.ingestion.rss.feed_config_loader import (
    load_feed_config,
)


def create_source():
    """Create a valid registered news source."""
    return NewsSource(
        source_id="example_news",
        name="Example News Publisher",
        base_url="https://example.com",
        country="IN",
        languages=["en", "hi"],
        collection_method="rss",
        enabled=False,
    )


def create_config_file(tmp_path, content):
    """Create a temporary RSS feed configuration file."""
    config_file = tmp_path / "rss_feeds.yaml"
    config_file.write_text(content, encoding="utf-8")
    return config_file


VALID_CONFIG = """
schema_version: 1
feeds:
  - source_id: example_news
    feed_id: example_news_main
    name: Example News Main RSS Feed
    feed_url: https://example.com/rss.xml
    enabled: false
    format: auto
    category: general
    country: IN
    languages:
      - en
      - hi
    tags:
      - example
"""


def test_load_feed_config_returns_feed_list(tmp_path):
    config_file = create_config_file(tmp_path, VALID_CONFIG)

    feeds = load_feed_config(
        config_file,
        [create_source()],
    )

    assert len(feeds) == 1
    assert feeds[0].feed_id == "example_news_main"


def test_loaded_feed_is_disabled_by_default(tmp_path):
    config = VALID_CONFIG.replace(
        "    enabled: false\n",
        "",
    )
    config_file = create_config_file(tmp_path, config)

    feeds = load_feed_config(
        config_file,
        [create_source()],
    )

    assert feeds[0].enabled is False


def test_load_feed_config_rejects_missing_file(tmp_path):
    missing_file = tmp_path / "missing.yaml"

    with pytest.raises(FileNotFoundError):
        load_feed_config(
            missing_file,
            [create_source()],
        )


def test_load_feed_config_rejects_invalid_schema_version(tmp_path):
    config = VALID_CONFIG.replace(
        "schema_version: 1",
        "schema_version: 2",
    )
    config_file = create_config_file(tmp_path, config)

    with pytest.raises(ValueError):
        load_feed_config(
            config_file,
            [create_source()],
        )


def test_load_feed_config_rejects_duplicate_feed_ids(tmp_path):
    duplicate_config = VALID_CONFIG.replace(
        "feeds:\n",
        "feeds:\n"
        "  - source_id: example_news\n"
        "    feed_id: example_news_main\n"
        "    name: Duplicate Feed\n"
        "    feed_url: https://example.com/another.xml\n"
        "    enabled: false\n"
        "    format: auto\n"
        "    category: general\n"
        "    country: IN\n"
        "    languages: [en]\n"
        "    tags: []\n",
    )

    config_file = create_config_file(
        tmp_path,
        duplicate_config,
    )

    with pytest.raises(ValueError):
        load_feed_config(
            config_file,
            [create_source()],
        )


def test_load_feed_config_rejects_unknown_source(tmp_path):
    config = VALID_CONFIG.replace(
        "source_id: example_news",
        "source_id: unknown_source",
    )
    config_file = create_config_file(tmp_path, config)

    with pytest.raises(ValueError):
        load_feed_config(
            config_file,
            [create_source()],
        )


def test_load_feed_config_rejects_invalid_feed_url(tmp_path):
    config = VALID_CONFIG.replace(
        "https://example.com/rss.xml",
        "ftp://example.com/rss.xml",
    )
    config_file = create_config_file(tmp_path, config)

    with pytest.raises(ValueError):
        load_feed_config(
            config_file,
            [create_source()],
        )


def test_load_feed_config_rejects_duplicate_source_feed_pair(
    tmp_path,
):
    config = VALID_CONFIG.replace(
        "feeds:\n",
        "feeds:\n"
        "  - source_id: example_news\n"
        "    feed_id: example_news_second\n"
        "    name: Second Feed\n"
        "    feed_url: https://example.com/rss.xml\n"
        "    enabled: false\n"
        "    format: auto\n"
        "    category: general\n"
        "    country: IN\n"
        "    languages: [en]\n"
        "    tags: []\n",
    )

    config_file = create_config_file(
        tmp_path,
        config,
    )

    with pytest.raises(ValueError):
        load_feed_config(
            config_file,
            [create_source()],
        )


def test_load_feed_config_rejects_invalid_yaml_structure(tmp_path):
    config_file = create_config_file(
        tmp_path,
        "schema_version: 1\nfeeds: invalid\n",
    )

    with pytest.raises(TypeError):
        load_feed_config(
            config_file,
            [create_source()],
        )


def test_load_feed_config_rejects_invalid_feed_object(tmp_path):
    config_file = create_config_file(
        tmp_path,
        """
schema_version: 1
feeds:
  - invalid
""",
    )

    with pytest.raises(TypeError):
        load_feed_config(
            config_file,
            [create_source()],
        )
