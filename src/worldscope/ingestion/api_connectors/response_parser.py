
import json
from datetime import UTC, datetime
from typing import Any

from worldscope.ingestion.api_connectors.models import APIEndpoint
from worldscope.ingestion.rss.models import RSSArticle


class APIResponseParseError(ValueError):
    """Raised when an API response cannot be parsed safely."""


def _get_nested_value(data: Any, path: str) -> Any:
    """Retrieve a value using a dot-separated JSON path."""

    current = data

    for key in path.split("."):
        if not isinstance(current, dict) or key not in current:
            raise APIResponseParseError(
                f"JSON path '{path}' could not be resolved."
            )

        current = current[key]

    return current



def _get_optional_value(record: dict, path: str | None) -> str | None:
    """Retrieve an optional string field from an article record."""

    if path is None:
        return None

    try:
        value = _get_nested_value(record, path)
    except APIResponseParseError:
        return None

    if value is None:
        return None

    if not isinstance(value, str):
        raise APIResponseParseError(
            f"Optional field '{path}' must contain a string or null."
        )

    value = value.strip()

    return value or None



def _parse_published_at(
    value: str | None,
) -> datetime | None:
    """Parse an ISO 8601 publication timestamp."""

    if value is None:
        return None

    try:
        published_at = datetime.fromisoformat(value)
    except ValueError as error:
        raise APIResponseParseError(
            f"Invalid publication timestamp: {value}"
        ) from error

    if published_at.tzinfo is None or published_at.utcoffset() is None:
        raise APIResponseParseError(
            "Publication timestamp must include a timezone."
        )

    return published_at.astimezone(UTC)


def parse_api_response(
    content: bytes,
    endpoint: APIEndpoint,
) -> list[RSSArticle]:
    """Parse a JSON API response into normalized RSSArticle objects."""

    if not isinstance(content, bytes):
        raise TypeError("API response content must be bytes.")

    if not isinstance(endpoint, APIEndpoint):
        raise TypeError("endpoint must be an APIEndpoint instance.")

    try:
        payload = json.loads(content.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise APIResponseParseError(
            "API response is not valid UTF-8 JSON."
        ) from error

    records = _get_nested_value(payload, endpoint.records_path)

    if not isinstance(records, list):
        raise APIResponseParseError(
            f"JSON path '{endpoint.records_path}' must resolve to a list."
        )

    articles = []

    for index, record in enumerate(records):
        try:
            if not isinstance(record, dict):
                raise APIResponseParseError(
                    "Article record must be a JSON object."
                )

            title = _get_nested_value(
                record,
                endpoint.fields.title,
            )

            article_url = _get_nested_value(
                record,
                endpoint.fields.article_url,
            )

            if not isinstance(title, str) or not title.strip():
                raise APIResponseParseError(
                    "Article title must be a non-empty string."
                )

            if (
                not isinstance(article_url, str)
                or not article_url.strip()
            ):
                raise APIResponseParseError(
                    "Article URL must be a non-empty string."
                )

            published_value = _get_optional_value(
                record,
                endpoint.fields.published_at,
            )

            author = _get_optional_value(
                record,
                endpoint.fields.author,
            )

            summary = _get_optional_value(
                record,
                endpoint.fields.summary,
            )

            article = RSSArticle(
                source_id=endpoint.source_id,
                title=title.strip(),
                article_url=article_url.strip(),
                published_at=_parse_published_at(published_value),
                author=author,
                summary=summary,
            )

            articles.append(article)

        except (TypeError, ValueError) as error:
            raise APIResponseParseError(
                f"Invalid article record at index {index}: {error}"
            ) from error

    return articles
