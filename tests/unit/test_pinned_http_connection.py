
from unittest.mock import Mock, patch

import pytest

from worldscope.ingestion.rss.secure_http_client import (
    PinnedHTTPConnection,
    PinnedHTTPSConnection,
)


@patch("worldscope.ingestion.rss.secure_http_client.socket.create_connection")
def test_http_connects_to_pinned_ip(mock_create_connection):
    fake_socket = Mock()
    mock_create_connection.return_value = fake_socket

    connection = PinnedHTTPConnection(
        host="example.com",
        port=80,
        pinned_ip="93.184.216.34",
    )

    connection.connect()

    mock_create_connection.assert_called_once_with(
        ("93.184.216.34", 80),
        None,
        None,
    )

    assert connection.sock is fake_socket


@patch("worldscope.ingestion.rss.secure_http_client.socket.create_connection")
def test_https_connects_to_pinned_ip(mock_create_connection):
    fake_socket = Mock()
    mock_create_connection.return_value = fake_socket

    fake_tls_socket = Mock()
    fake_context = Mock()
    fake_context.wrap_socket.return_value = fake_tls_socket

    connection = PinnedHTTPSConnection(
        host="example.com",
        port=443,
        pinned_ip="93.184.216.34",
        context=fake_context,
    )

    connection.connect()

    mock_create_connection.assert_called_once_with(
        ("93.184.216.34", 443),
        None,
        None,
    )

    fake_context.wrap_socket.assert_called_once_with(
        fake_socket,
        server_hostname="example.com",
    )

    assert connection.sock is fake_tls_socket


@pytest.mark.parametrize(
    "pinned_ip",
    [
        "127.0.0.1",
        "192.168.1.1",
        "10.0.0.1",
        "169.254.1.1",
        "::1",
        "not-an-ip",
    ],
)
def test_non_public_or_invalid_pinned_ip_is_rejected(pinned_ip):
    with pytest.raises(ValueError):
        PinnedHTTPConnection(
            host="example.com",
            port=80,
            pinned_ip=pinned_ip,
        )


@patch("worldscope.ingestion.rss.secure_http_client.socket.create_connection")
def test_https_socket_is_closed_if_tls_handshake_fails(
    mock_create_connection,
):
    fake_socket = Mock()
    mock_create_connection.return_value = fake_socket

    fake_context = Mock()
    fake_context.wrap_socket.side_effect = OSError("TLS failure")

    connection = PinnedHTTPSConnection(
        host="example.com",
        port=443,
        pinned_ip="93.184.216.34",
        context=fake_context,
    )

    with pytest.raises(OSError, match="TLS failure"):
        connection.connect()

    fake_socket.close.assert_called_once()
