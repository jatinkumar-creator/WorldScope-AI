
from unittest.mock import patch

import pytest

from worldscope.ingestion.rss.network_security import (
    ResolvedDestination,
)
from worldscope.ingestion.secure_http.connection import (
    PinnedHTTPConnection,
    PinnedHTTPSConnection,
    SecureHTTPConfig,
    create_pinned_connection,
)

PUBLIC_IP = "93.184.216.34"


@patch(
    "worldscope.ingestion.secure_http.connection.resolve_public_destination"
)
def test_http_factory_uses_validated_ip(mock_resolve):
    mock_resolve.return_value = ResolvedDestination(
        scheme="http",
        hostname="example.com",
        port=80,
        ip_addresses=(PUBLIC_IP,),
    )

    connection = create_pinned_connection(
        "http://example.com/rss.xml"
    )

    assert isinstance(connection, PinnedHTTPConnection)
    assert connection.pinned_ip == PUBLIC_IP
    assert connection.host == "example.com"
    assert connection.port == 80

    mock_resolve.assert_called_once_with(
        "http://example.com/rss.xml"
    )


@patch(
    "worldscope.ingestion.secure_http.connection.resolve_public_destination"
)
def test_https_factory_uses_validated_ip(mock_resolve):
    mock_resolve.return_value = ResolvedDestination(
        scheme="https",
        hostname="example.com",
        port=443,
        ip_addresses=(PUBLIC_IP,),
    )

    connection = create_pinned_connection(
        "https://example.com/rss.xml"
    )

    assert isinstance(connection, PinnedHTTPSConnection)
    assert connection.pinned_ip == PUBLIC_IP
    assert connection.host == "example.com"
    assert connection.port == 443


@patch(
    "worldscope.ingestion.secure_http.connection.resolve_public_destination"
)
def test_factory_uses_first_validated_ip(mock_resolve):
    mock_resolve.return_value = ResolvedDestination(
        scheme="https",
        hostname="example.com",
        port=443,
        ip_addresses=(
            "93.184.216.34",
            "93.184.216.35",
        ),
    )

    connection = create_pinned_connection(
        "https://example.com/rss.xml"
    )

    assert connection.pinned_ip == "93.184.216.34"


@patch(
    "worldscope.ingestion.secure_http.connection.resolve_public_destination"
)
def test_factory_preserves_custom_port(mock_resolve):
    mock_resolve.return_value = ResolvedDestination(
        scheme="https",
        hostname="example.com",
        port=8443,
        ip_addresses=(PUBLIC_IP,),
    )

    connection = create_pinned_connection(
        "https://example.com:8443/rss.xml"
    )

    assert connection.port == 8443


@patch(
    "worldscope.ingestion.secure_http.connection.resolve_public_destination"
)
def test_factory_uses_custom_configuration(mock_resolve):
    mock_resolve.return_value = ResolvedDestination(
        scheme="https",
        hostname="example.com",
        port=443,
        ip_addresses=(PUBLIC_IP,),
    )

    config = SecureHTTPConfig(connect_timeout_seconds=8)

    connection = create_pinned_connection(
        "https://example.com/rss.xml",
        config=config,
    )

    assert connection.timeout == 8


@pytest.mark.parametrize(
    "feed_url",
    [
        "",
        "ftp://example.com/rss.xml",
        "https:///rss.xml",
        "https://user:password@example.com/rss.xml",
    ],
)
def test_factory_rejects_invalid_urls(feed_url):
    with pytest.raises(ValueError):
        create_pinned_connection(feed_url)


@patch(
    "worldscope.ingestion.secure_http.connection.resolve_public_destination"
)
def test_factory_rejects_empty_validated_ip_list(mock_resolve):
    mock_resolve.return_value = ResolvedDestination(
        scheme="https",
        hostname="example.com",
        port=443,
        ip_addresses=(),
    )

    with pytest.raises(ValueError, match="No validated"):
        create_pinned_connection(
            "https://example.com/rss.xml"
        )
