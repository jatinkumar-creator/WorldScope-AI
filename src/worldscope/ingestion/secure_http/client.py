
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
    """Raised when a secure HTTP request cannot be completed."""


class SecureHTTPClient:
    """Fetches HTTP resources using validated, pinned connections."""

    def __init__(self, config: SecureHTTPConfig | None = None):
        self.config = config or SecureHTTPConfig()

        if not isinstance(self.config, SecureHTTPConfig):
            raise TypeError("config must be a SecureHTTPConfig instance.")

    def _read_bounded_response(self, response) -> bytes:
        """Read a response without exceeding the configured size limit."""

        chunks = []
        total_bytes = 0

        while total_bytes <= self.config.max_response_bytes:
            remaining_bytes = self.config.max_response_bytes - total_bytes
            bytes_to_read = min(
                READ_CHUNK_SIZE,
                remaining_bytes + 1,
            )

            chunk = response.read(bytes_to_read)

            if not chunk:
                break

            if not isinstance(chunk, bytes):
                raise SecureHTTPError(
                    "HTTP response returned invalid content."
                )

            chunks.append(chunk)
            total_bytes += len(chunk)

            if total_bytes > self.config.max_response_bytes:
                raise SecureHTTPError(
                    "HTTP response exceeds the maximum allowed size."
                )

        return b"".join(chunks)

    def fetch_content(self, url: str) -> bytes:
        """Fetch an HTTP resource with security and response-size limits."""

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

                if response.status in REDIRECT_STATUS_CODES:
                    location = response.getheader("Location")

                    if not location:
                        raise SecureHTTPError(
                            "Redirect response did not provide a Location."
                        )

                    if redirects_followed >= self.config.max_redirects:
                        raise SecureHTTPError(
                            "Maximum redirect limit exceeded."
                        )

                    next_url = urljoin(current_url, location)
                    current_url = validate_feed_url(next_url)
                    redirects_followed += 1
                    continue

                if not 200 <= response.status < 300:
                    raise SecureHTTPError(
                        f"HTTP server returned status {response.status}."
                    )

                content_length = response.getheader("Content-Length")

                if content_length is not None:
                    try:
                        declared_size = int(content_length)
                    except ValueError as error:
                        raise SecureHTTPError(
                            "Server returned an invalid Content-Length."
                        ) from error

                    if declared_size < 0:
                        raise SecureHTTPError(
                            "Server returned a negative Content-Length."
                        )

                    if declared_size > self.config.max_response_bytes:
                        raise SecureHTTPError(
                            "HTTP response exceeds the maximum allowed size."
                        )

                return self._read_bounded_response(response)

            except SecureHTTPError:
                raise

            except (TimeoutError, OSError, HTTPException, URLError) as error:
                raise SecureHTTPError(
                    f"Unable to securely fetch resource: {error}"
                ) from error

            finally:
                if response is not None:
                    response.close()

                if connection is not None:
                    connection.close()
