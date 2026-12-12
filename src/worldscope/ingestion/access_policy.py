
from dataclasses import dataclass

from worldscope.ingestion.models import (
    ALLOWED_METHODS,
    NewsSource,
)


@dataclass(frozen=True)
class PolicyDecision:
    """Represents the result of a source access policy check."""

    allowed: bool
    reason: str


class SourcePolicyValidator:
    """Checks whether a news source is eligible for collection."""

    def validate(self, source: NewsSource) -> PolicyDecision:
        """Validate a news source against collection policies."""

        if not isinstance(source, NewsSource):
            raise TypeError("Expected a NewsSource instance.")

        # Check whether the source is enabled.
        if not source.enabled:
            return PolicyDecision(
                allowed=False,
                reason="Source is disabled.",
            )

        # Check whether permission has been approved.
        if source.permission_status != "approved":
            return PolicyDecision(
                allowed=False,
                reason="Source permission is not approved.",
            )

        # Check whether robots.txt review is approved.
        if source.robots_review_status != "approved":
            return PolicyDecision(
                allowed=False,
                reason="Robots.txt review is not approved.",
            )

        # Check whether Terms of Service review is approved.
        if source.terms_review_status != "approved":
            return PolicyDecision(
                allowed=False,
                reason="Terms of Service review is not approved.",
            )

        # Check whether the collection method is supported.
        if source.collection_method not in ALLOWED_METHODS:
            return PolicyDecision(
                allowed=False,
                reason="Unsupported collection method.",
            )

        # Check whether full-text retention is permitted.
        if (
            source.store_full_text
            and source.retention_mode != "full_text_permitted"
        ):
            return PolicyDecision(
                allowed=False,
                reason="Full-text retention is not permitted.",
            )

        return PolicyDecision(
            allowed=True,
            reason="Source passed all access policy checks.",
        )
