
from pathlib import Path

import yaml

from worldscope.ingestion.models import NewsSource
from worldscope.ingestion.rss.models import RSSFeed
from worldscope.ingestion.rss.url_validator import validate_feed_url

ALLOWED_FORMATS = {"auto", "rss", "atom"}

ALLOWED_CATEGORIES = {
    "general",
    "politics",
    "economy",
    "conflict",
    "crime",
    "environment",
    "disaster",
    "humanitarian",
    "science",
    "technology",
}


def load_feed_config(
    file_path: str | Path,
    registered_sources: list[NewsSource],
) -> list[RSSFeed]:
    """Load and validate RSS/Atom feed configurations from YAML."""

    config_path = Path(file_path)

    if not config_path.is_file():
        raise FileNotFoundError(
            f"Feed configuration not found: {config_path}"
        )

    if not isinstance(registered_sources, list):
        raise TypeError("Registered sources must be a list.")

    source_registry = {}

    for source in registered_sources:
        if not isinstance(source, NewsSource):
            raise TypeError(
                "Every registered source must be a NewsSource."
            )

        if source.source_id in source_registry:
            raise ValueError(
                f"Duplicate registered source: {source.source_id}"
            )

        source_registry[source.source_id] = source

    with config_path.open("r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    if not isinstance(config, dict):
        raise TypeError(
            "Feed configuration must be a YAML mapping."
        )

    if config.get("schema_version") != 1:
        raise ValueError(
            "Unsupported or missing feed schema version."
        )

    feeds_data = config.get("feeds")

    if not isinstance(feeds_data, list):
        raise TypeError("'feeds' must be a YAML list.")

    feeds = []
    seen_feed_ids = set()
    seen_source_feed_pairs = set()

    for index, feed_data in enumerate(feeds_data):
        if not isinstance(feed_data, dict):
            raise TypeError(
                f"Feed at position {index} must be a mapping."
            )

        required_fields = {
            "source_id",
            "feed_id",
            "name",
            "feed_url",
        }

        missing_fields = required_fields - feed_data.keys()

        if missing_fields:
            raise ValueError(
                f"Feed at position {index} is missing fields: "
                f"{', '.join(sorted(missing_fields))}"
            )

        source_id = feed_data["source_id"]
        feed_id = feed_data["feed_id"]

        if not isinstance(source_id, str) or not source_id.strip():
            raise ValueError("Feed source ID cannot be empty.")

        if not isinstance(feed_id, str) or not feed_id.strip():
            raise ValueError("Feed ID cannot be empty.")

        source_id = source_id.strip()
        feed_id = feed_id.strip()

        if source_id not in source_registry:
            raise ValueError(
                f"Unknown source ID: {source_id}"
            )

        if feed_id in seen_feed_ids:
            raise ValueError(
                f"Duplicate feed ID: {feed_id}"
            )

        name = feed_data["name"]

        if not isinstance(name, str) or not name.strip():
            raise ValueError("Feed name cannot be empty.")

        feed_url = validate_feed_url(feed_data["feed_url"])

        source_feed_pair = (source_id, feed_url)

        if source_feed_pair in seen_source_feed_pairs:
            raise ValueError(
                f"Duplicate source/feed pair: {source_feed_pair}"
            )

        enabled = feed_data.get("enabled", False)

        if not isinstance(enabled, bool):
            raise TypeError(
                "Feed enabled must be a boolean."
            )

        if enabled and not source_registry[source_id].enabled:
            raise ValueError(
                f"Cannot enable feed '{feed_id}' because "
                f"source '{source_id}' is disabled."
            )

        feed_format = feed_data.get("format", "auto")

        if feed_format not in ALLOWED_FORMATS:
            raise ValueError("Unsupported feed format.")

        category = feed_data.get("category", "general")

        if category not in ALLOWED_CATEGORIES:
            raise ValueError("Unsupported feed category.")

        country = feed_data.get(
            "country",
            source_registry[source_id].country,
        )

        languages = feed_data.get(
            "languages",
            source_registry[source_id].languages,
        )

        tags = feed_data.get("tags", [])

        if not isinstance(country, str) or not country.strip():
            raise ValueError("Feed country cannot be empty.")

        if (
            not isinstance(languages, list)
            or not languages
            or not all(
                isinstance(language, str) and language.strip()
                for language in languages
            )
        ):
            raise ValueError(
                "Feed languages must be a non-empty list."
            )

        if (
            not isinstance(tags, list)
            or not all(isinstance(tag, str) for tag in tags)
        ):
            raise TypeError(
                "Feed tags must be a list of strings."
            )

        feeds.append(
            RSSFeed(
                source_id=source_id,
                feed_url=feed_url,
                enabled=enabled,
                feed_id=feed_id,
                name=name.strip(),
                format=feed_format,
                category=category,
                country=country.strip(),
                languages=languages,
                tags=tags,
            )
        )

        seen_feed_ids.add(feed_id)
        seen_source_feed_pairs.add(source_feed_pair)

    return feeds
