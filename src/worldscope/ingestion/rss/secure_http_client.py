
import ipaddress
import socket
import ssl
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPSConnection
from urllib.parse import urlsplit

from worldscope.ingestion.rss.network_security import (
    resolve_public_destination,
)

DEFAULT_USER_AGENT = (
    "WorldScopeBot/0.1 "
    "(+https://github.com/jatinkumar-creator/WorldScope-AI)"
)

DEFAULT_CONNECT_TIMEOUT_SECONDS = 5
DEFAULT_READ_TIMEOUT_SECONDS = 10
DEFAULT_MAX_RESPONSE_BYTES = 2 * 1024 * 1024
DEFAULT_MAX_REDIRECTS = 3


@dataclass(frozen=True)
class SecureHTTPConfig:
    """Configuration for secure HTTP requests."""

    user_agent: str = DEFAULT_USER_AGENT
    connect_timeout_seconds: int = DEFAULT_CONNECT_TIMEOUT_SECONDS
    read_timeout_seconds: int = DEFAULT_READ_TIMEOUT_SECONDS
    max_response_bytes: int = DEFAULT_MAX_RESPONSE_BYTES
    max_redirects: int = DEFAULT_MAX_REDIRECTS

    def __post_init__(self):
        if not isinstance(self.user_agent, str) or not self.user_agent.strip():
            raise ValueError("User agent cannot be empty.")

        if (
            not isinstance(self.connect_timeout_seconds, int)
            or isinstance(self.connect_timeout_seconds, bool)
            or self.connect_timeout_seconds <= 0
        ):
            raise ValueError("Connect timeout must be a positive integer.")

        if (
            not isinstance(self.read_timeout_seconds, int)
            or isinstance(self.read_timeout_seconds, bool)
            or self.read_timeout_seconds <= 0
        ):
            raise ValueError("Read timeout must be a positive integer.")

        if (
            not isinstance(self.max_response_bytes, int)
            or isinstance(self.max_response_bytes, bool)
            or self.max_response_bytes <= 0
        ):
            raise ValueError("Maximum response size must be a positive integer.")

        if (
            not isinstance(self.max_redirects, int)
            or isinstance(self.max_redirects, bool)
            or self.max_redirects < 0
        ):
            raise ValueError("Maximum redirects must be a non-negative integer.")


class PinnedHTTPConnection(HTTPConnection):
    """
    HTTP connection that connects directly to a validated IP address.

    The original hostname is retained for the HTTP Host header.
    """

    def __init__(
        self,
        host: str,
        port: int,
        pinned_ip: str,
        timeout: float | None = None,
    ):
        self.pinned_ip = self._validate_pinned_ip(pinned_ip)

        super().__init__(
            host=host,
            port=port,
            timeout=timeout,
        )

    @staticmethod
    def _validate_pinned_ip(pinned_ip: str) -> str:
        """Validate that the supplied IP address is globally routable."""

        if not isinstance(pinned_ip, str):
            raise TypeError("Pinned IP must be a string.")

        try:
            address = ipaddress.ip_address(pinned_ip)
        except ValueError as error:
            raise ValueError("Pinned IP address is invalid.") from error

        if not address.is_global:
            raise ValueError("Pinned IP must be globally routable.")

        return str(address)

    def connect(self):
        """Open a TCP connection directly to the pinned IP."""

        self.sock = socket.create_connection(
            (self.pinned_ip, self.port),
            self.timeout,
            self.source_address,
        )


class PinnedHTTPSConnection(HTTPSConnection):
    """
    HTTPS connection pinned to a validated IP address.

    TCP connects to the pinned IP, while TLS uses the original hostname
    for SNI and certificate hostname verification.
    """

    def __init__(
        self,
        host: str,
        port: int,
        pinned_ip: str,
        timeout: float | None = None,
        context: ssl.SSLContext | None = None,
    ):
        self.pinned_ip = PinnedHTTPConnection._validate_pinned_ip(
            pinned_ip
        )

        if context is None:
            context = ssl.create_default_context()

        super().__init__(
            host=host,
            port=port,
            timeout=timeout,
            context=context,
        )

    def connect(self):
        """Connect to the pinned IP and perform verified TLS."""

        raw_socket = socket.create_connection(
            (self.pinned_ip, self.port),
            self.timeout,
            self.source_address,
        )

        try:
            self.sock = self._context.wrap_socket(
                raw_socket,
                server_hostname=self.host,
            )
        except Exception:
            raw_socket.close()
            raise
    
def create_pinned_connection(
    feed_url: str,
    config: SecureHTTPConfig | None = None,
) -> HTTPConnection:
    """
    Create an HTTP or HTTPS connection using a validated IP address.

    DNS resolution and public-IP validation happen before the
    connection object is created. The connection itself uses the
    validated IP, not the hostname, for TCP connectivity.

    The returned connection is not connected until request() is called.
    """

    if config is None:
        config = SecureHTTPConfig()

    if not isinstance(config, SecureHTTPConfig):
        raise TypeError("config must be a SecureHTTPConfig instance.")

    if not isinstance(feed_url, str) or not feed_url.strip():
        raise ValueError("Feed URL cannot be empty.")

    try:
        parsed = urlsplit(feed_url.strip())
        port = parsed.port
    except ValueError as error:
        raise ValueError("Feed URL is malformed.") from error

    scheme = parsed.scheme.lower()
    hostname = parsed.hostname

    if scheme not in {"http", "https"}:
        raise ValueError("Feed URL must use HTTP or HTTPS.")

    if not hostname:
        raise ValueError("Feed URL must contain a hostname.")

    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Feed URL cannot contain credentials.")

    # Resolve and validate the publisher's destination.
    destination = resolve_public_destination(feed_url)

    if not destination.ip_addresses:
        raise ValueError("No validated destination IP addresses available.")

    # Select an IP that has already passed public-address validation.
    pinned_ip = destination.ip_addresses[0]

    destination_port = port or (443 if scheme == "https" else 80)

    if scheme == "https":
        return PinnedHTTPSConnection(
            host=hostname,
            port=destination_port,
            pinned_ip=pinned_ip,
            timeout=config.connect_timeout_seconds,
        )

    return PinnedHTTPConnection(
        host=hostname,
        port=destination_port,
        pinned_ip=pinned_ip,
        timeout=config.connect_timeout_seconds,
    )
