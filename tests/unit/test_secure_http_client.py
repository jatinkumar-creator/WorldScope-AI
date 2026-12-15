
from unittest.mock import MagicMock

import pytest

from worldscope.ingestion.secure_http.client import (
    SecureHTTPClient,
    SecureHTTPError,
)
from worldscope.ingestion.secure_http.connection import SecureHTTPConfig


def create_mock_response(
    status=200,
    content=b"Test response",
    headers=None,
):
    response = MagicMock()
    response.status = status
    response.read.side_effect = [content, b""]
    response.close = MagicMock()
    response.getheader.side_effect = lambda name: (
        headers or {}
    ).get(name)
    return response


def create_mock_connection(response):
    connection = MagicMock()
    connection.sock = MagicMock()
    connection.getresponse.return_value = response
    return connection


def configure_mock_connection(monkeypatch, connection):
    monkeypatch.setattr(
        "worldscope.ingestion.secure_http.client.validate_feed_url",
        lambda url: url,
    )
    monkeypatch.setattr(
        "worldscope.ingestion.secure_http.client.create_pinned_connection",
        lambda url, config: connection,
    )


def test_successful_response_is_returned(monkeypatch):
    response = create_mock_response(content=b"Article HTML")
    connection = create_mock_connection(response)
    configure_mock_connection(monkeypatch, connection)

    client = SecureHTTPClient()

    result = client.fetch_content("https://example.com/article")

    assert result == b"Article HTML"
    connection.connect.assert_called_once()
    connection.request.assert_called_once()
    connection.close.assert_called_once()
    response.close.assert_called_once()


def test_read_timeout_is_applied(monkeypatch):
    response = create_mock_response()
    connection = create_mock_connection(response)
    configure_mock_connection(monkeypatch, connection)

    client = SecureHTTPClient()
    client.fetch_content("https://example.com/article")

    connection.sock.settimeout.assert_called_once_with(
        client.config.read_timeout_seconds
    )


def test_non_success_status_is_rejected(monkeypatch):
    response = create_mock_response(status=500)
    connection = create_mock_connection(response)
    configure_mock_connection(monkeypatch, connection)

    client = SecureHTTPClient()

    with pytest.raises(SecureHTTPError, match="status 500"):
        client.fetch_content("https://example.com/article")

    connection.close.assert_called_once()
    response.close.assert_called_once()


def test_redirect_is_followed(monkeypatch):
    redirect_response = create_mock_response(
        status=302,
        content=b"",
        headers={"Location": "/news"},
    )
    success_response = create_mock_response(content=b"Final content")

    connections = iter(
        [
            create_mock_connection(redirect_response),
            create_mock_connection(success_response),
        ]
    )
    validated_urls = []

    def validate_url(url):
        validated_urls.append(url)
        return url

    monkeypatch.setattr(
        "worldscope.ingestion.secure_http.client.validate_feed_url",
        validate_url,
    )
    monkeypatch.setattr(
        "worldscope.ingestion.secure_http.client.create_pinned_connection",
        lambda url, config: next(connections),
    )

    client = SecureHTTPClient()
    result = client.fetch_content("https://example.com/article")

    assert result == b"Final content"
    assert validated_urls == [
        "https://example.com/article",
        "https://example.com/news",
    ]


def test_missing_redirect_location_is_rejected(monkeypatch):
    response = create_mock_response(status=302, content=b"")
    connection = create_mock_connection(response)
    configure_mock_connection(monkeypatch, connection)

    client = SecureHTTPClient()

    with pytest.raises(SecureHTTPError, match="Location"):
        client.fetch_content("https://example.com/article")

    connection.close.assert_called_once()


def test_oversized_response_is_rejected(monkeypatch):
    config = SecureHTTPConfig(max_response_bytes=10)
    response = create_mock_response(content=b"A" * 11)
    connection = create_mock_connection(response)
    configure_mock_connection(monkeypatch, connection)

    client = SecureHTTPClient(config)

    with pytest.raises(SecureHTTPError, match="maximum allowed size"):
        client.fetch_content("https://example.com/article")

    connection.close.assert_called_once()


def test_declared_oversized_response_is_rejected(monkeypatch):
    config = SecureHTTPConfig(max_response_bytes=10)
    response = create_mock_response(
        content=b"",
        headers={"Content-Length": "100"},
    )
    connection = create_mock_connection(response)
    configure_mock_connection(monkeypatch, connection)

    client = SecureHTTPClient(config)

    with pytest.raises(SecureHTTPError, match="maximum allowed size"):
        client.fetch_content("https://example.com/article")


def test_connection_error_is_wrapped(monkeypatch):
    connection = MagicMock()
    connection.connect.side_effect = OSError("Connection refused")

    configure_mock_connection(monkeypatch, connection)

    client = SecureHTTPClient()

    with pytest.raises(SecureHTTPError, match="Unable to securely fetch"):
        client.fetch_content("https://example.com/article")

    connection.close.assert_called_once()



def test_redirect_limit_is_enforced(monkeypatch):
    config = SecureHTTPConfig(max_redirects=0)
    response = create_mock_response(
        status=302,
        content=b"",
        headers={"Location": "/next"},
    )
    connection = create_mock_connection(response)
    configure_mock_connection(monkeypatch, connection)

    client = SecureHTTPClient(config)

    with pytest.raises(SecureHTTPError, match="redirect limit"):
        client.fetch_content("https://example.com/article")

    connection.close.assert_called_once()


def test_invalid_content_length_is_rejected(monkeypatch):
    response = create_mock_response(
        headers={"Content-Length": "invalid"},
    )
    connection = create_mock_connection(response)
    configure_mock_connection(monkeypatch, connection)

    client = SecureHTTPClient()

    with pytest.raises(SecureHTTPError, match="invalid Content-Length"):
        client.fetch_content("https://example.com/article")


def test_negative_content_length_is_rejected(monkeypatch):
    response = create_mock_response(
        headers={"Content-Length": "-10"},
    )
    connection = create_mock_connection(response)
    configure_mock_connection(monkeypatch, connection)

    client = SecureHTTPClient()

    with pytest.raises(SecureHTTPError, match="negative Content-Length"):
        client.fetch_content("https://example.com/article")


def test_non_bytes_response_is_rejected(monkeypatch):
    response = create_mock_response()
    response.read.side_effect = ["invalid", b""]
    connection = create_mock_connection(response)
    configure_mock_connection(monkeypatch, connection)

    client = SecureHTTPClient()

    with pytest.raises(SecureHTTPError, match="invalid content"):
        client.fetch_content("https://example.com/article")


def test_invalid_configuration_is_rejected():
    with pytest.raises(TypeError, match="SecureHTTPConfig"):
        SecureHTTPClient(config="invalid")
