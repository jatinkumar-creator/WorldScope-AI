
import socket
from unittest.mock import patch

import pytest

from worldscope.ingestion.rss.network_security import (
    validate_public_destination,
)


def make_dns_result(ip_address):
    return (
        socket.AF_INET,
        socket.SOCK_STREAM,
        socket.IPPROTO_TCP,
        "",
        (ip_address, 443),
    )


@patch("worldscope.ingestion.secure_http.network_security.socket.getaddrinfo")
def test_public_ip_address_is_accepted(mock_getaddrinfo):
    mock_getaddrinfo.return_value = [
        make_dns_result("93.184.216.34")
    ]

    result = validate_public_destination(
        "https://example.com/rss.xml"
    )

    assert result == ["93.184.216.34"]


@pytest.mark.parametrize(
    "ip_address",
    [
        "127.0.0.1",
        "192.168.1.1",
        "10.0.0.1",
        "169.254.1.1",
        "0.0.0.0",
        "::1",
        "fc00::1",
        "fe80::1",
    ],
)
@patch("worldscope.ingestion.secure_http.network_security.socket.getaddrinfo")
def test_non_public_ip_addresses_are_blocked(
    mock_getaddrinfo,
    ip_address,
):
    mock_getaddrinfo.return_value = [
        make_dns_result(ip_address)
    ]

    with pytest.raises(ValueError, match="non-public"):
        validate_public_destination(
            "https://example.com/rss.xml"
        )


@patch("worldscope.ingestion.secure_http.network_security.socket.getaddrinfo")
def test_mixed_public_and_private_dns_results_are_blocked(
    mock_getaddrinfo,
):
    mock_getaddrinfo.return_value = [
        make_dns_result("93.184.216.34"),
        make_dns_result("192.168.1.1"),
    ]

    with pytest.raises(ValueError, match="non-public"):
        validate_public_destination(
            "https://example.com/rss.xml"
        )


@patch("worldscope.ingestion.secure_http.network_security.socket.getaddrinfo")
def test_dns_resolution_failure_is_rejected(mock_getaddrinfo):
    mock_getaddrinfo.side_effect = socket.gaierror(
        "DNS resolution failed"
    )

    with pytest.raises(ValueError, match="could not be resolved"):
        validate_public_destination(
            "https://unknown.example/rss.xml"
        )


@patch("worldscope.ingestion.secure_http.network_security.socket.getaddrinfo")
def test_empty_dns_results_are_rejected(mock_getaddrinfo):
    mock_getaddrinfo.return_value = []

    with pytest.raises(ValueError, match="no IP addresses"):
        validate_public_destination(
            "https://example.com/rss.xml"
        )


def test_non_string_url_is_rejected():
    with pytest.raises(TypeError, match="string"):
        validate_public_destination(123)


def test_unsupported_scheme_is_rejected():
    with pytest.raises(ValueError, match="HTTP or HTTPS"):
        validate_public_destination(
            "ftp://example.com/rss.xml"
        )


def test_missing_hostname_is_rejected():
    with pytest.raises(ValueError, match="hostname"):
        validate_public_destination("/rss.xml")


from worldscope.ingestion.rss.network_security import (
    ResolvedDestination,
    resolve_public_destination,
)


@patch("worldscope.ingestion.secure_http.network_security.socket.getaddrinfo")
def test_resolve_public_destination_returns_structured_data(
    mock_getaddrinfo,
):
    mock_getaddrinfo.return_value = [
        make_dns_result("93.184.216.34")
    ]

    result = resolve_public_destination(
        "https://example.com/rss.xml"
    )

    assert isinstance(result, ResolvedDestination)
    assert result.scheme == "https"
    assert result.hostname == "example.com"
    assert result.port == 443
    assert result.ip_addresses == ("93.184.216.34",)


@patch("worldscope.ingestion.secure_http.network_security.socket.getaddrinfo")
def test_http_destination_uses_default_port(mock_getaddrinfo):
    mock_getaddrinfo.return_value = [
        make_dns_result("93.184.216.34")
    ]

    result = resolve_public_destination(
        "http://example.com/rss.xml"
    )

    assert result.port == 80


@patch("worldscope.ingestion.secure_http.network_security.socket.getaddrinfo")
def test_custom_port_is_preserved(mock_getaddrinfo):
    mock_getaddrinfo.return_value = [
        make_dns_result("93.184.216.34")
    ]

    result = resolve_public_destination(
        "https://example.com:8443/rss.xml"
    )

    assert result.port == 8443


@patch("worldscope.ingestion.secure_http.network_security.socket.getaddrinfo")
def test_duplicate_dns_addresses_are_removed(mock_getaddrinfo):
    mock_getaddrinfo.return_value = [
        make_dns_result("93.184.216.34"),
        make_dns_result("93.184.216.34"),
    ]

    result = resolve_public_destination(
        "https://example.com/rss.xml"
    )

    assert result.ip_addresses == ("93.184.216.34",)


@patch("worldscope.ingestion.secure_http.network_security.socket.getaddrinfo")
def test_multiple_public_dns_addresses_are_preserved(
    mock_getaddrinfo,
):
    mock_getaddrinfo.return_value = [
        make_dns_result("93.184.216.35"),
        make_dns_result("93.184.216.34"),
    ]

    result = resolve_public_destination(
        "https://example.com/rss.xml"
    )

    assert result.ip_addresses == (
        "93.184.216.34",
        "93.184.216.35",
    )


def test_resolved_destination_is_immutable():
    destination = ResolvedDestination(
        scheme="https",
        hostname="example.com",
        port=443,
        ip_addresses=("93.184.216.34",),
    )

    with pytest.raises(AttributeError):
        destination.hostname = "other.example.com"


@patch("worldscope.ingestion.secure_http.network_security.socket.getaddrinfo")
def test_existing_validator_remains_compatible(mock_getaddrinfo):
    mock_getaddrinfo.return_value = [
        make_dns_result("93.184.216.34")
    ]

    result = validate_public_destination(
        "https://example.com/rss.xml"
    )

    assert result == ["93.184.216.34"]
