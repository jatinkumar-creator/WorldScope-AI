
import pytest

from worldscope.ingestion.api_connectors.models import (
    APIEndpoint,
    APIFieldMapping,
)


@pytest.fixture
def field_mapping():
    return APIFieldMapping(
        title="headline",
        article_url="url",
        published_at="published",
        author="author",
        summary="description",
    )


def test_valid_field_mapping(field_mapping):
    assert field_mapping.title == "headline"
    assert field_mapping.article_url == "url"


def test_field_mapping_requires_title():
    with pytest.raises(ValueError):
        APIFieldMapping(
            title="",
            article_url="url",
        )


def test_field_mapping_requires_article_url():
    with pytest.raises(ValueError):
        APIFieldMapping(
            title="headline",
            article_url="",
        )


def test_valid_api_endpoint(field_mapping):
    endpoint = APIEndpoint(
        endpoint_id="example_news_api",
        source_id="example_news",
        endpoint_url="https://example.com/api/news",
        records_path="articles",
        fields=field_mapping,
    )

    assert endpoint.endpoint_id == "example_news_api"
    assert endpoint.source_id == "example_news"
    assert endpoint.enabled is False


@pytest.mark.parametrize(
    "endpoint_url",
    [
        "ftp://example.com/api/news",
        "https://user:password@example.com/api/news",
        "https://example.com/api/news#fragment",
        "https://example.com/api/news?token=secret",
    ],
)
def test_rejects_invalid_endpoint_urls(field_mapping, endpoint_url):
    with pytest.raises((ValueError, TypeError)):
        APIEndpoint(
            endpoint_id="example_news_api",
            source_id="example_news",
            endpoint_url=endpoint_url,
            records_path="articles",
            fields=field_mapping,
        )


def test_rejects_empty_records_path(field_mapping):
    with pytest.raises(ValueError):
        APIEndpoint(
            endpoint_id="example_news_api",
            source_id="example_news",
            endpoint_url="https://example.com/api/news",
            records_path=" ",
            fields=field_mapping,
        )


def test_rejects_invalid_field_mapping_type():
    with pytest.raises(TypeError):
        APIEndpoint(
            endpoint_id="example_news_api",
            source_id="example_news",
            endpoint_url="https://example.com/api/news",
            records_path="articles",
            fields={"title": "headline"},
        )
