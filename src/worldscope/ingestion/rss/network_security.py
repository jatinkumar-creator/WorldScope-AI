
import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True)
class ResolvedDestination:
    """Represents a hostname and its validated public IP addresses."""

    scheme: str
    hostname: str
    port: int
    ip_addresses: tuple[str, ...]


def resolve_public_destination(feed_url: str) -> ResolvedDestination:
    """
    Resolve a feed URL and validate all returned IP addresses.

    This is DNS preflight validation only. It does not establish
    a secure HTTP connection or prevent DNS rebinding by itself.
    """

    if not isinstance(feed_url, str):
        raise TypeError("Feed URL must be a string.")

    feed_url = feed_url.strip()

    if not feed_url:
        raise ValueError("Feed URL cannot be empty.")

    if any(character.isspace() for character in feed_url):
        raise ValueError("Feed URL cannot contain whitespace.")

    try:
        parsed = urlsplit(feed_url)
        port = parsed.port
    except ValueError as error:
        raise ValueError("Feed URL is malformed.") from error

    hostname = parsed.hostname

    if parsed.scheme and parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError("Feed URL must use HTTP or HTTPS.")

    if not hostname:
        raise ValueError("Feed URL must contain a hostname.")

    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Feed URL cannot contain credentials.")

    scheme = parsed.scheme.lower()

    if scheme not in {"http", "https"}:
        raise ValueError("Feed URL must use HTTP or HTTPS.")

    destination_port = port or (443 if scheme == "https" else 80)

    try:
        results = socket.getaddrinfo(
            hostname,
            destination_port,
            type=socket.SOCK_STREAM,
        )
    except socket.gaierror as error:
        raise ValueError(
            "Feed hostname could not be resolved."
        ) from error

    if not results:
        raise ValueError("Feed hostname returned no IP addresses.")

    resolved_ips = set()

    for result in results:
        try:
            address = result[4][0]
            ip = ipaddress.ip_address(address)
        except (ValueError, IndexError, TypeError) as error:
            raise ValueError(
                "DNS returned an invalid IP address."
            ) from error

        # Reject the entire hostname if any DNS answer is non-public.
        if not ip.is_global:
            raise ValueError(
                f"Feed hostname resolves to a non-public IP address: {ip}"
            )

        resolved_ips.add(str(ip))

    return ResolvedDestination(
        scheme=scheme,
        hostname=hostname,
        port=destination_port,
        ip_addresses=tuple(sorted(resolved_ips)),
    )


def validate_public_destination(feed_url: str) -> list[str]:
    """
    Backward-compatible helper returning validated IP addresses.

    For new code, prefer resolve_public_destination() because it
    also preserves the hostname, scheme and port.
    """

    destination = resolve_public_destination(feed_url)
    return list(destination.ip_addresses)
