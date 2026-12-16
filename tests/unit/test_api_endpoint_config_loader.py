
import pytest
import yaml

from worldscope.ingestion.api_connectors.config_loader import (
    load_api_endpoint_config,
)
from worldscope.ingestion.models import NewsSource
from worldscope.ingestion.source_registry import SourceRegistry


@pytest.fixture
def source_registry():
    registry = SourceRegistry()

    registry.add_source(
        NewsSource(
            source_id="example_news",
            name="Example News",
            base_url="https://example.com",
            country="Global",
            languages=["en"],
            collection_method="api",
            enabled=False,
        )
    )

    return registry


@pytest.fixture
def valid_config():
    return {
        "schema_version": 1,
        "api_endpoints": [
            {
                "endpoint_id": "example_news_api",
                "source_id": "example_news",
                "endpoint_url": "https://example.com/api/news",
                "records_path": "articles",
                "enabled": False,
                "fields": {
                    "title": "headline",
                    "article_url": "url",
                    "published_at": "published",
                    "author": "author",
                    "summary": "description",
                },
            }
        ],
    }


def write_config(tmp_path, config):
    config_path = tmp_path / "api_endpoints.yaml"
    config_path.write_text(
        yaml.safe_dump(config),
        encoding="utf-8",
    )
    return config_path


def test_load_valid_endpoint(
    tmp_path,
    source_registry,
    valid_config,
):
    config_path = write_config(tmp_path, valid_config)

    endpoints = load_api_endpoint_config(
        config_path,
        source_registry,
    )

    assert len(endpoints) == 1
    assert endpoints[0].endpoint_id == "example_news_api"
    assert endpoints[0].source_id == "example_news"
    assert endpoints[0].enabled is False
    assert endpoints[0].fields.title == "headline"


def test_rejects_unsupported_schema_version(
    tmp_path,
    source_registry,
    valid_config,
):
    valid_config["schema_version"] = 2

    with pytest.raises(ValueError):
        load_api_endpoint_config(
            write_config(tmp_path, valid_config),
            source_registry,
        )


def test_rejects_unknown_source(
    tmp_path,
    source_registry,
    valid_config,
):
    valid_config["api_endpoints"][0]["source_id"] = "unknown"

    with pytest.raises(ValueError):
        load_api_endpoint_config(
            write_config(tmp_path, valid_config),
            source_registry,
        )


def test_rejects_non_api_source(
    tmp_path,
    valid_config,
):
    registry = SourceRegistry()

    registry.add_source(
        NewsSource(
            source_id="example_news",
            name="Example News",
            base_url="https://example.com",
            country="Global",
            languages=["en"],
            collection_method="rss",
            enabled=False,
        )
    )

    with pytest.raises(ValueError, match="collection_method"):
        load_api_endpoint_config(
            write_config(tmp_path, valid_config),
            registry,
        )


def test_rejects_endpoint_from_another_origin(
    tmp_path,
    source_registry,
    valid_config,
):
    valid_config["api_endpoints"][0]["endpoint_url"] = (
        "https://other.example/api/news"
    )

    with pytest.raises(ValueError, match="registered origin"):
        load_api_endpoint_config(
            write_config(tmp_path, valid_config),
            source_registry,
        )


def test_accepts_equivalent_default_port(
    tmp_path,
    source_registry,
    valid_config,
):
    valid_config["api_endpoints"][0]["endpoint_url"] = (
        "https://example.com:443/api/news"
    )

    endpoints = load_api_endpoint_config(
        write_config(tmp_path, valid_config),
        source_registry,
    )

    assert len(endpoints) == 1


def test_rejects_duplicate_endpoint_ids(
    tmp_path,
    source_registry,
    valid_config,
):
    duplicate = valid_config["api_endpoints"][0].copy()
    valid_config["api_endpoints"].append(duplicate)

    with pytest.raises(ValueError, match="Duplicate"):
        load_api_endpoint_config(
            write_config(tmp_path, valid_config),
            source_registry,
        )


def test_rejects_unsupported_endpoint_key(
    tmp_path,
    source_registry,
    valid_config,
):
    valid_config["api_endpoints"][0]["api_key"] = "secret"

    with pytest.raises(ValueError, match="Unsupported endpoint keys"):
        load_api_endpoint_config(
            write_config(tmp_path, valid_config),
            source_registry,
        )


def test_rejects_unsupported_field_mapping(
    tmp_path,
    source_registry,
    valid_config,
):
    valid_config["api_endpoints"][0]["fields"]["full_text"] = "content"

    with pytest.raises(ValueError, match="Unsupported field mappings"):
        load_api_endpoint_config(
            write_config(tmp_path, valid_config),
            source_registry,
        )


def test_rejects_missing_required_endpoint_key(
    tmp_path,
    source_registry,
    valid_config,
):
    del valid_config["api_endpoints"][0]["records_path"]

    with pytest.raises(ValueError, match="Missing endpoint keys"):
        load_api_endpoint_config(
            write_config(tmp_path, valid_config),
            source_registry,
        )


def test_rejects_non_list_endpoint_configuration(
    tmp_path,
    source_registry,
):
    config = {
        "schema_version": 1,
        "api_endpoints": {},
    }

    with pytest.raises(TypeError, match="YAML list"):
        load_api_endpoint_config(
            write_config(tmp_path, config),
            source_registry,
        )


def test_rejects_non_mapping_configuration(
    tmp_path,
    source_registry,
):
    config_path = tmp_path / "api_endpoints.yaml"
    config_path.write_text("- invalid", encoding="utf-8")

    with pytest.raises(TypeError, match="YAML mapping"):
        load_api_endpoint_config(
            config_path,
            source_registry,
        )


def test_rejects_missing_configuration_file(
    tmp_path,
    source_registry,
):
    with pytest.raises(FileNotFoundError):
        load_api_endpoint_config(
            tmp_path / "missing.yaml",
            source_registry,
        )


def test_rejects_invalid_source_registry(
    tmp_path,
    valid_config,
):
    with pytest.raises(TypeError, match="SourceRegistry"):
        load_api_endpoint_config(
            write_config(tmp_path, valid_config),
            object(),
        )
