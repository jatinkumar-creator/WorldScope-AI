
from dataclasses import dataclass
from http.client import HTTPException
from urllib.error import URLError
from urllib.parse import urljoin, urlsplit

from worldscope.ingestion.secure_http.connection import (
    SecureHTTPConfig,
    create_pinned_connection,
)
from worldscope.ingestion.secure_http.url_validator import (
    validate_feed_url,
)

REDIRECT_STATUS_CODES = {301, 302, 303, 307, 308}
READ_CHUNK_SIZE = 64 * 1024


class SecureHTTPError(Exception):
    """Raised when a secure HTTP request cannot be completed safely."""

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
    ):
        super().__init__(message)

        if status_code is not None and (
            not isinstance(status_code, int)
            or isinstance(status_code, bool)
            or not 100 <= status_code <= 599
        ):
            raise ValueError("Invalid HTTP status code.")

        self.status_code = status_code


@dataclass(frozen=True)
class SecureHTTPResponse:
    """Contains the content and metadata returned by a secure HTTP request."""

    content: bytes
    status_code: int
    content_type: str | None
    final_url: str

    def __post_init__(self):
        if not isinstance(self.content, bytes):
            raise TypeError("content must be bytes.")

        if (
            isinstance(self.status_code, bool)
            or not isinstance(self.status_code, int)
        ):
            raise TypeError("status_code must be an integer.")

        if self.content_type is not None and not isinstance(
            self.content_type, str
        ):
            raise TypeError("content_type must be a string or None.")

        if not isinstance(self.final_url, str) or not self.final_url.strip():
            raise ValueError("final_url cannot be empty.")


class SecureHTTPClient:
    """HTTP client with URL validation, pinned connections, and bounded reads."""

    def __init__(self, config: SecureHTTPConfig | None = None):
        self.config = config or SecureHTTPConfig()

        if not isinstance(self.config, SecureHTTPConfig):
            raise TypeError("config must be a SecureHTTPConfig instance.")

    @staticmethod
    def _is_same_origin(first_url: str, second_url: str) -> bool:
        """Check whether two URLs share the same scheme, host, and port."""

        first = urlsplit(first_url)
        second = urlsplit(second_url)

        first_scheme = first.scheme.lower()
        second_scheme = second.scheme.lower()

        first_hostname = first.hostname
        second_hostname = second.hostname

        if not first_hostname or not second_hostname:
            return False

        first_port = first.port or (
            443 if first_scheme == "https" else 80
        )
        second_port = second.port or (
            443 if second_scheme == "https" else 80
        )

        return (
            first_scheme == second_scheme
            and first_hostname.lower() == second_hostname.lower()
            and first_port == second_port
        )

    def _read_bounded_response(self, response) -> bytes:
        """Read a response without exceeding the configured size limit."""

        content = bytearray()

        while True:
            remaining_bytes = self.config.max_response_bytes - len(content)

            # Read one extra byte to detect responses exceeding the limit.
            read_size = min(READ_CHUNK_SIZE, remaining_bytes + 1)

            chunk = response.read(read_size)

            if not isinstance(chunk, bytes):
                raise SecureHTTPError(
                    "Received invalid content: response body must contain bytes."
                )

            if not chunk:
                break

            content.extend(chunk)

            if len(content) > self.config.max_response_bytes:
                raise SecureHTTPError(
                    "Response exceeds maximum allowed size."
                )

        return bytes(content)

    def fetch_response(self, url: str) -> SecureHTTPResponse:
        """
        Fetch a URL and return its content with response metadata.

        Redirect destinations are validated before another connection
        is created. Each connection uses the existing pinned-connection
        infrastructure.
        """

        current_url = validate_feed_url(url)
        redirects_followed = 0

        while True:
            connection = None
            response = None

            try:
                connection = create_pinned_connection(
                    current_url,
                    self.config,
                )

                connection.connect()

                if connection.sock is not None:
                    connection.sock.settimeout(
                        self.config.read_timeout_seconds
                    )

                parsed_url = urlsplit(current_url)

                request_target = parsed_url.path or "/"

                if parsed_url.query:
                    request_target += f"?{parsed_url.query}"

                connection.request(
                    "GET",
                    request_target,
                    headers={
                        "User-Agent": self.config.user_agent,
                        "Accept": "*/*",
                        "Accept-Encoding": "identity",
                    },
                )

                response = connection.getresponse()

                # Follow redirects only after validating the destination.
                if response.status in REDIRECT_STATUS_CODES:
                    location = response.getheader("Location")

                    if not location:
                        raise SecureHTTPError(
                            "Redirect response did not include a Location header.",
                            status_code=response.status,
                        )

                    if redirects_followed >= self.config.max_redirects:
                        raise SecureHTTPError(
                            "Maximum redirect limit exceeded.",
                            status_code=response.status,
                        )

                    next_url = urljoin(current_url, location)
                    validated_next_url = validate_feed_url(next_url)

                    # Optionally enforce strict same-origin redirects.
                    if (
                        self.config.same_origin_redirects_only
                        and not self._is_same_origin(
                            current_url,
                            validated_next_url,
                        )
                    ):
                        raise SecureHTTPError(
                            "Cross-origin redirects are not allowed.",
                            status_code=response.status,
                        )

                    current_url = validated_next_url
                    redirects_followed += 1
                    continue

                # Reject unsuccessful HTTP responses.
                if not 200 <= response.status < 300:
                    raise SecureHTTPError(
                        f"HTTP request failed with status {response.status}.",
                        status_code=response.status,
                    )

                # Validate Content-Length if supplied by the server.
                content_length = response.getheader("Content-Length")

                if content_length is not None:
                    try:
                        declared_length = int(content_length)
                    except (TypeError, ValueError) as error:
                        raise SecureHTTPError(
                            "Received invalid Content-Length header."
                        ) from error

                    if declared_length < 0:
                        raise SecureHTTPError(
                            "Received negative Content-Length header."
                        )

                    if declared_length > self.config.max_response_bytes:
                        raise SecureHTTPError(
                            "Declared response exceeds maximum allowed size."
                        )

                # Read the body within the configured size limit.
                content = self._read_bounded_response(response)

                # Capture metadata from the final successful response.
                content_type = response.getheader("Content-Type")

                return SecureHTTPResponse(
                    content=content,
                    status_code=response.status,
                    content_type=content_type,
                    final_url=current_url,
                )

            except SecureHTTPError:
                raise

            except (
                TimeoutError,
                OSError,
                HTTPException,
                URLError,
            ) as error:
                raise SecureHTTPError(
                    f"Unable to securely fetch URL: {error}"
                ) from error

            finally:
                # Release resources on success, errors, and redirects.
                if response is not None:
                    response.close()

                if connection is not None:
                    connection.close()

    def fetch_content(self, url: str) -> bytes:
        """
        Fetch a URL and return only its response body.

        Preserved for backward compatibility with existing RSS components.
        """

        return self.fetch_response(url).content
