"""Backward-compatible exports for the shared secure HTTP connection module."""

from worldscope.ingestion.secure_http.connection import (
    DEFAULT_CONNECT_TIMEOUT_SECONDS,
    DEFAULT_MAX_REDIRECTS,
    DEFAULT_MAX_RESPONSE_BYTES,
    DEFAULT_READ_TIMEOUT_SECONDS,
    DEFAULT_USER_AGENT,
    PinnedHTTPConnection,
    PinnedHTTPSConnection,
    SecureHTTPConfig,
    create_pinned_connection,
)

__all__ = [
    "DEFAULT_CONNECT_TIMEOUT_SECONDS",
    "DEFAULT_MAX_REDIRECTS",
    "DEFAULT_MAX_RESPONSE_BYTES",
    "DEFAULT_READ_TIMEOUT_SECONDS",
    "DEFAULT_USER_AGENT",
    "PinnedHTTPConnection",
    "PinnedHTTPSConnection",
    "SecureHTTPConfig",
    "create_pinned_connection",
]