
from pathlib import Path

import yaml

from worldscope.ingestion.models import NewsSource


def load_source_config(file_path: str | Path) -> list[NewsSource]:
    """Load and validate news sources from a YAML file."""

    config_path = Path(file_path)

    if not config_path.is_file():
        raise FileNotFoundError(
            f"Source configuration not found: {config_path}"
        )

    with config_path.open("r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    if not isinstance(config, dict):
        raise TypeError("Configuration must be a YAML mapping.")

    if config.get("schema_version") != 1:
        raise ValueError("Unsupported or missing schema version.")

    sources_data = config.get("sources")

    if not isinstance(sources_data, list):
        raise TypeError("'sources' must be a YAML list.")

    sources = []

    for index, source_data in enumerate(sources_data):
        if not isinstance(source_data, dict):
            raise TypeError(
                f"Source at position {index} must be a mapping."
            )

        # Apply safe defaults for source review statuses.
        source_data = source_data.copy()

        source_data.setdefault(
            "robots_review_status",
            "pending_review",
        )

        source_data.setdefault(
            "terms_review_status",
            "pending_review",
        )

        try:
            source = NewsSource(**source_data)
        except (TypeError, ValueError) as error:
            raise ValueError(
                f"Invalid source at position {index}: {error}"
            ) from error

        sources.append(source)

    source_ids = [source.source_id for source in sources]

    if len(source_ids) != len(set(source_ids)):
        raise ValueError("Duplicate source IDs found in configuration.")

    return sources
