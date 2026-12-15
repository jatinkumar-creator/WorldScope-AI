
import pytest
import yaml

from worldscope.ingestion.config_loader import load_source_config
from worldscope.ingestion.source_registry import SourceRegistry


def test_load_valid_source_config(tmp_path):
    config_file = tmp_path / "sources.yaml"

    config_file.write_text(
        """
schema_version: 1
sources:
  - source_id: test_news
    name: Test News
    base_url: https://example.com
    country: IN
    languages:
      - en
    collection_method: rss
    enabled: false
    permission_status: pending_review
        """,
        encoding="utf-8",
    )

    sources = load_source_config(config_file)

    assert len(sources) == 1
    assert sources[0].source_id == "test_news"
    assert sources[0].enabled is False


def test_missing_config_file():
    with pytest.raises(FileNotFoundError):
        load_source_config("missing_sources.yaml")


def test_unsupported_schema_version(tmp_path):
    config_file = tmp_path / "sources.yaml"

    config_file.write_text(
        "schema_version: 2\nsources: []",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Unsupported"):
        load_source_config(config_file)


def test_duplicate_source_ids_rejected(tmp_path):
    config_file = tmp_path / "sources.yaml"

    config_file.write_text(
        """
schema_version: 1
sources:
  - source_id: duplicate
    name: First
    base_url: https://example.com
    country: IN
    languages: [en]
  - source_id: duplicate
    name: Second
    base_url: https://example.org
    country: IN
    languages: [en]
        """,
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Duplicate"):
        load_source_config(config_file)

def test_non_mapping_config_rejected(tmp_path):
    config_file = tmp_path / "sources.yaml"
    config_file.write_text("- item1\n- item2", encoding="utf-8")

    with pytest.raises(TypeError, match="YAML mapping"):
        load_source_config(config_file)


def test_sources_must_be_a_list(tmp_path):
    config_file = tmp_path / "sources.yaml"
    config_file.write_text(
        "schema_version: 1\nsources: invalid",
        encoding="utf-8",
    )

    with pytest.raises(TypeError, match="YAML list"):
        load_source_config(config_file)


def test_source_entry_must_be_a_mapping(tmp_path):
    config_file = tmp_path / "sources.yaml"
    config_file.write_text(
        "schema_version: 1\nsources:\n  - invalid",
        encoding="utf-8",
    )

    with pytest.raises(TypeError, match="must be a mapping"):
        load_source_config(config_file)


def test_yaml_sources_can_be_registered(tmp_path):
    config_file = tmp_path / "sources.yaml"

    config_file.write_text(
        """
schema_version: 1
sources:
  - source_id: news_one
    name: News One
    base_url: https://example.com
    country: IN
    languages: [en]
  - source_id: news_two
    name: News Two
    base_url: https://example.org
    country: US
    languages: [en]
        """,
        encoding="utf-8",
    )

    sources = load_source_config(config_file)

    registry = SourceRegistry()
    registry.add_sources(sources)

    assert registry.count() == 2
    assert registry.get_source("news_one").name == "News One"
    assert registry.get_source("news_two").name == "News Two"


def test_bulk_registration_is_atomic(tmp_path):
    config_file = tmp_path / "sources.yaml"

    config_file.write_text(
        """
schema_version: 1
sources:
  - source_id: duplicate
    name: First
    base_url: https://example.com
    country: IN
    languages: [en]
  - source_id: duplicate
    name: Second
    base_url: https://example.org
    country: US
    languages: [en]
        """,
        encoding="utf-8",
    )

    registry = SourceRegistry()
    

    from worldscope.ingestion.models import NewsSource

    first = NewsSource(
        source_id="duplicate",
        name="First",
        base_url="https://example.com",
        country="IN",
        languages=["en"],
    )

    second = NewsSource(
        source_id="duplicate",
        name="Second",
        base_url="https://example.org",
        country="US",
        languages=["en"],
    )

    with pytest.raises(ValueError, match="already exists"):
        registry.add_sources([first, second])

    assert registry.count() == 0


def test_bulk_registration_rejects_existing_source(approved_source=None):
    from worldscope.ingestion.models import NewsSource

    registry = SourceRegistry()

    existing = NewsSource(
        source_id="existing",
        name="Existing News",
        base_url="https://example.com",
        country="IN",
        languages=["en"],
    )

    duplicate = NewsSource(
        source_id="existing",
        name="Duplicate News",
        base_url="https://example.org",
        country="US",
        languages=["en"],
    )

    registry.add_source(existing)

    with pytest.raises(ValueError, match="already exists"):
        registry.add_sources([duplicate])

    assert registry.count() == 1


def test_empty_yaml_document_rejected(tmp_path):
    config_file = tmp_path / "sources.yaml"
    config_file.write_text("", encoding="utf-8")

    with pytest.raises(TypeError, match="YAML mapping"):
        load_source_config(config_file)


def test_missing_schema_version_rejected(tmp_path):
    config_file = tmp_path / "sources.yaml"
    config_file.write_text("sources: []", encoding="utf-8")

    with pytest.raises(ValueError, match="schema version"):
        load_source_config(config_file)


def test_missing_sources_rejected(tmp_path):
    config_file = tmp_path / "sources.yaml"
    config_file.write_text("schema_version: 1", encoding="utf-8")

    with pytest.raises(TypeError, match="YAML list"):
        load_source_config(config_file)


def test_review_status_defaults_are_applied(tmp_path):
    config_file = tmp_path / "sources.yaml"

    config_file.write_text(
        """
schema_version: 1
sources:
  - source_id: review_news
    name: Review News
    base_url: https://example.com
    country: IN
    languages: [en]
        """,
        encoding="utf-8",
    )

    sources = load_source_config(config_file)

    assert sources[0].robots_review_status == "pending_review"
    assert sources[0].terms_review_status == "pending_review"


def test_invalid_source_configuration_rejected(tmp_path):
    config_file = tmp_path / "sources.yaml"

    config_file.write_text(
        """
schema_version: 1
sources:
  - source_id: invalid_news
    name: Invalid News
    base_url: invalid-url
    country: IN
    languages: [en]
        """,
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Invalid source at position 0"):
        load_source_config(config_file)


def test_invalid_yaml_syntax_rejected(tmp_path):
    config_file = tmp_path / "sources.yaml"

    config_file.write_text(
        """
schema_version: 1
sources:
  - source_id: [invalid
        """,
        encoding="utf-8",
    )

    with pytest.raises(yaml.YAMLError):
        load_source_config(config_file)


def test_global_collection_policy_defaults_are_applied(tmp_path):
    config_file = tmp_path / "sources.yaml"

    config_file.write_text(
        """
schema_version: 1
collection_policy:
  schedule_mode: fixed
  retention_mode: permitted_excerpt
sources:
  - source_id: global_news
    name: Global News
    base_url: https://example.com
    country: IN
    languages: [en]
        """,
        encoding="utf-8",
    )

    sources = load_source_config(config_file)

    assert sources[0].schedule_mode == "fixed"
    assert sources[0].retention_mode == "permitted_excerpt"

    # A retention preference must not grant storage permission.
    assert sources[0].store_excerpt is False
    assert sources[0].store_full_text is False


def test_source_policy_overrides_global_defaults(tmp_path):
    config_file = tmp_path / "sources.yaml"

    config_file.write_text(
        """
schema_version: 1
collection_policy:
  schedule_mode: fixed
  retention_mode: metadata_only
sources:
  - source_id: override_news
    name: Override News
    base_url: https://example.com
    country: IN
    languages: [en]
    schedule_mode: adaptive
    retention_mode: permitted_excerpt
        """,
        encoding="utf-8",
    )

    sources = load_source_config(config_file)

    assert sources[0].schedule_mode == "adaptive"
    assert sources[0].retention_mode == "permitted_excerpt"


def test_invalid_collection_policy_type_rejected(tmp_path):
    config_file = tmp_path / "sources.yaml"

    config_file.write_text(
        """
schema_version: 1
collection_policy: invalid
sources: []
        """,
        encoding="utf-8",
    )

    with pytest.raises(TypeError, match="collection_policy"):
        load_source_config(config_file)


def test_unsupported_global_schedule_mode_rejected(tmp_path):
    config_file = tmp_path / "sources.yaml"

    config_file.write_text(
        """
schema_version: 1
collection_policy:
  schedule_mode: unsupported
sources: []
        """,
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="schedule_mode"):
        load_source_config(config_file)

def test_unsupported_collection_policy_key_rejected(tmp_path):
    config_file = tmp_path / "sources.yaml"

    config_file.write_text(
        """
schema_version: 1
collection_policy:
  unknown_setting: true
sources: []
        """,
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Unsupported collection policy keys"):
        load_source_config(config_file)

def test_unsupported_global_retention_mode_rejected(tmp_path):
    config_file = tmp_path / "sources.yaml"

    config_file.write_text(
        """
schema_version: 1
collection_policy:
  retention_mode: unsupported
sources: []
        """,
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="retention_mode"):
        load_source_config(config_file)

def test_empty_collection_policy_is_allowed(tmp_path):
    config_file = tmp_path / "sources.yaml"

    config_file.write_text(
        """
schema_version: 1
collection_policy: {}
sources:
  - source_id: default_news
    name: Default News
    base_url: https://example.com
    country: IN
    languages: [en]
        """,
        encoding="utf-8",
    )

    sources = load_source_config(config_file)

    assert sources[0].schedule_mode == "adaptive"
    assert sources[0].retention_mode == "metadata_only"