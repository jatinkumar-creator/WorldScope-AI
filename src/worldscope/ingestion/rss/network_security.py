"""Backward-compatible exports for shared HTTP network security."""

from worldscope.ingestion.secure_http.network_security import (
    ResolvedDestination,
    resolve_public_destination,
    validate_public_destination,
)

__all__ = [
    "ResolvedDestination",
    "resolve_public_destination",
    "validate_public_destination",
]