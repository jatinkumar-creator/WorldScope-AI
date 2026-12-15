"""Backward-compatible exports for shared HTTP URL validation."""

from worldscope.ingestion.secure_http.url_validator import (
    validate_feed_url,
)

__all__ = ["validate_feed_url"]