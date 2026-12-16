
import json
from datetime import UTC, datetime

import pytest

from worldscope.ingestion.api_connectors.models import (
    APIEndpoint,
    APIFieldMapping,
)
from worldscope.ingestion.api_connectors.response_parser import (
    APIResponseParseError,
    parse_api_response,
)


@pytest.fixture
def endpoint():
    return APIEndpoint(
        endpoint_id="example_news_api",
        source_id="example_news",
        endpoint_url="https://example.com/api/news",
        records_path="data.articles",
        fields=APIFieldMapping(
            title="metadata.headline",
            article_url="links.canonical",
            published_at="published",
            author="author",
            summary="description",
        ),
    )


@pytest.fixture
def sample_payload():
    return {
        "data": {
            "articles": [
                {
                    "metadata": {
                        "headline": "Global Technology Update"
                    },
                    "links": {
                        "canonical": "https://example.com/article-1"
                    },
                    "published": "2026-12-16T10:00:00Z",
                    "author": "Example News Desk",
                    "description": "A technology news update.",
                }
            ]
        }
    }


def test_parse_valid_nested_json(endpoint, sample_payload):
    articles = parse_api_response(
        json.dumps(sample_payload).encode("utf-8"),
        endpoint,
    )

    assert len(articles) == 1
    assert articles[0].source_id == "example_news"
    assert articles[0].title == "Global Technology Update"
    assert articles[0].article_url == (
        "https://example.com/article-1"
    )
    assert articles[0].author == "Example News Desk"
    assert articles[0].summary == "A technology news update."
    assert articles[0].published_at == datetime(
        2026, 12, 16, 10, 0, tzinfo=UTC
    )


def test_parse_multiple_articles(endpoint):
    payload = {
        "data": {
            "articles": [
                {
                    "metadata": {"headline": "Article One"},
                    "links": {
                        "canonical": "https://example.com/1"
                    },
                },
                {
                    "metadata": {"headline": "Article Two"},
                    "links": {
                        "canonical": "https://example.com/2"
                    },
                },
            ]
        }
    }

    articles = parse_api_response(
        json.dumps(payload).encode(),
        endpoint,
    )

    assert len(articles) == 2
    assert articles[1].title == "Article Two"
    assert articles[0].published_at is None


def test_parse_empty_article_list(endpoint):
    payload = {"data": {"articles": []}}

    articles = parse_api_response(
        json.dumps(payload).encode(),
        endpoint,
    )

    assert articles == []


@pytest.mark.parametrize(
    "content",
    [
        b"not-json",
        b"\xff\xfe",
        b'{"data":',
    ],
)
def test_rejects_invalid_json(endpoint, content):
    with pytest.raises(APIResponseParseError):
        parse_api_response(content, endpoint)


def test_rejects_missing_records_path(endpoint):
    payload = {"articles": []}

    with pytest.raises(APIResponseParseError):
        parse_api_response(json.dumps(payload).encode(), endpoint)


def test_rejects_non_list_records(endpoint):
    payload = {"data": {"articles": {}}}

    with pytest.raises(APIResponseParseError):
        parse_api_response(json.dumps(payload).encode(), endpoint)


def test_rejects_missing_title(endpoint):
    payload = {
        "data": {
            "articles": [
                {
                    "links": {
                        "canonical": "https://example.com/1"
                    }
                }
            ]
        }
    }

    with pytest.raises(APIResponseParseError):
        parse_api_response(json.dumps(payload).encode(), endpoint)


def test_rejects_invalid_publication_date(endpoint):
    payload = {
        "data": {
            "articles": [
                {
                    "metadata": {"headline": "Example"},
                    "links": {
                        "canonical": "https://example.com/1"
                    },
                    "published": "not-a-date",
                }
            ]
        }
    }

    with pytest.raises(APIResponseParseError):
        parse_api_response(json.dumps(payload).encode(), endpoint)


def test_rejects_timezone_naive_publication_date(endpoint):
    payload = {
        "data": {
            "articles": [
                {
                    "metadata": {"headline": "Example"},
                    "links": {
                        "canonical": "https://example.com/1"
                    },
                    "published": "2026-12-16T10:00:00",
                }
            ]
        }
    }

    with pytest.raises(APIResponseParseError):
        parse_api_response(json.dumps(payload).encode(), endpoint)


def test_rejects_non_string_article_url(endpoint):
    payload = {
        "data": {
            "articles": [
                {
                    "metadata": {"headline": "Example"},
                    "links": {"canonical": 123},
                }
            ]
        }
    }

    with pytest.raises(APIResponseParseError):
        parse_api_response(json.dumps(payload).encode(), endpoint)


def test_rejects_non_object_article_record(endpoint):
    payload = {"data": {"articles": ["invalid"]}}

    with pytest.raises(APIResponseParseError):
        parse_api_response(json.dumps(payload).encode(), endpoint)


def test_rejects_string_content(endpoint):
    with pytest.raises(TypeError):
        parse_api_response("not bytes", endpoint)



def test_missing_optional_fields_return_none(endpoint):
    payload = {
        "data": {
            "articles": [
                {
                    "metadata": {"headline": "Article One"},
                    "links": {
                        "canonical": "https://example.com/1"
                    },
                }
            ]
        }
    }

    articles = parse_api_response(
        json.dumps(payload).encode(),
        endpoint,
    )

    assert len(articles) == 1
    assert articles[0].published_at is None
    assert articles[0].author is None
    assert articles[0].summary is None
