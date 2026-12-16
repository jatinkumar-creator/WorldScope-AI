
from pathlib import Path
from urllib.parse import urlsplit

import yaml

from worldscope.ingestion.api_connectors.models import (
    APIEndpoint,
    APIFieldMapping,
)
from worldscope.ingestion.source_registry import SourceRegistry


def _get_origin(url: str) -> tuple[str, str, int]:
    """Return a normalized URL origin."""

    parsed = urlsplit(url)

    scheme = parsed.scheme.lower()
    hostname = parsed.hostname.lower() if parsed.hostname else ""
    port = parsed.port or (443 if scheme == "https" else 80)

    return scheme, hostname, port


def load_api_endpoint_config(
    file_path: str | Path,
    source_registry: SourceRegistry,
) -> list[APIEndpoint]:
    """Load and validate API endpoint definitions from YAML."""

    if not isinstance(source_registry, SourceRegistry):
        raise TypeError(
            "source_registry must be a SourceRegistry instance."
        )

    config_path = Path(file_path)

    if not config_path.is_file():
        raise FileNotFoundError(
            f"API endpoint configuration not found: {config_path}"
        )

    with config_path.open("r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    if not isinstance(config, dict):
        raise TypeError("Configuration must be a YAML mapping.")

    if set(config) != {"schema_version", "api_endpoints"}:
        raise ValueError("Unsupported API endpoint configuration keys.")

    if config.get("schema_version") != 1:
        raise ValueError("Unsupported or missing schema version.")

    endpoints_data = config.get("api_endpoints")

    if not isinstance(endpoints_data, list):
        raise TypeError("'api_endpoints' must be a YAML list.")

    endpoints = []

    for index, endpoint_data in enumerate(endpoints_data):
        if not isinstance(endpoint_data, dict):
            raise TypeError(
                f"Endpoint at position {index} must be a mapping."
            )

        allowed_keys = {
            "endpoint_id",
            "source_id",
            "endpoint_url",
            "records_path",
            "enabled",
            "fields",
        }

        unsupported_keys = set(endpoint_data) - allowed_keys

        if unsupported_keys:
            raise ValueError(
                f"Unsupported endpoint keys at position {index}: "
                f"{', '.join(sorted(unsupported_keys))}"
            )

        required_keys = {
            "endpoint_id",
            "source_id",
            "endpoint_url",
            "records_path",
            "fields",
        }

        missing_keys = required_keys - set(endpoint_data)

        if missing_keys:
            raise ValueError(
                f"Missing endpoint keys at position {index}: "
                f"{', '.join(sorted(missing_keys))}"
            )

        fields_data = endpoint_data["fields"]

        if not isinstance(fields_data, dict):
            raise TypeError(
                f"Fields at endpoint position {index} must be a mapping."
            )

        allowed_field_keys = {
            "title",
            "article_url",
            "published_at",
            "author",
            "summary",
        }

        unsupported_fields = set(fields_data) - allowed_field_keys

        if unsupported_fields:
            raise ValueError(
                "Unsupported field mappings: "
                f"{', '.join(sorted(unsupported_fields))}"
            )

        try:
            fields = APIFieldMapping(**fields_data)
            endpoint = APIEndpoint(
                **{
                    **endpoint_data,
                    "fields": fields,
                }
            )

            source = source_registry.get_source(endpoint.source_id)

        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(
                f"Invalid API endpoint at position {index}: {error}"
            ) from error

        if source.collection_method != "api":
            raise ValueError(
                f"Source '{source.source_id}' must use "
                "collection_method='api'."
            )

        if _get_origin(source.base_url) != _get_origin(
            endpoint.endpoint_url
        ):
            raise ValueError(
                f"API endpoint '{endpoint.endpoint_id}' must belong "
                f"to the registered origin of source '{source.source_id}'."
            )

        endpoints.append(endpoint)

    endpoint_ids = [
        endpoint.endpoint_id for endpoint in endpoints
    ]

    if len(endpoint_ids) != len(set(endpoint_ids)):
        raise ValueError("Duplicate API endpoint IDs found.")

    return endpoints
