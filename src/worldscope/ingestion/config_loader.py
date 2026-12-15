
from pathlib import Path

import yaml

from worldscope.ingestion.models import (
    ALLOWED_RETENTION_MODES,
    ALLOWED_SCHEDULE_MODES,
    NewsSource,
)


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

    # Validate optional global collection policy.
    collection_policy = config.get("collection_policy", {})

    if not isinstance(collection_policy, dict):
        raise TypeError("'collection_policy' must be a YAML mapping.")

    allowed_policy_keys = {
        "schedule_mode",
        "retention_mode",
    }

    unsupported_keys = set(collection_policy) - allowed_policy_keys

    if unsupported_keys:
        raise ValueError(
            "Unsupported collection policy keys: "
            f"{', '.join(sorted(unsupported_keys))}"
        )

    global_schedule_mode = collection_policy.get("schedule_mode")

    if (
        global_schedule_mode is not None
        and global_schedule_mode not in ALLOWED_SCHEDULE_MODES
    ):
        raise ValueError("Invalid global schedule_mode.")

    global_retention_mode = collection_policy.get("retention_mode")

    if (
        global_retention_mode is not None
        and global_retention_mode not in ALLOWED_RETENTION_MODES
    ):
        raise ValueError("Invalid global retention_mode.")

    sources_data = config.get("sources")

    if not isinstance(sources_data, list):
        raise TypeError("'sources' must be a YAML list.")

    sources = []

    for index, source_data in enumerate(sources_data):
        if not isinstance(source_data, dict):
            raise TypeError(
                f"Source at position {index} must be a mapping."
            )

        source_data = source_data.copy()

        # Apply global defaults without overriding publisher settings.
        source_data.setdefault(
            "schedule_mode",
            global_schedule_mode or "adaptive",
        )

        source_data.setdefault(
            "retention_mode",
            global_retention_mode or "metadata_only",
        )

        # Apply safe defaults for source review statuses.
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
