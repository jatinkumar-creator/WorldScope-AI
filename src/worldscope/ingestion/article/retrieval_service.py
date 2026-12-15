import sqlite3
from datetime import UTC, datetime
from email.message import Message
from urllib.parse import urlsplit

from worldscope.database.article_repository import ArticleRepository
from worldscope.database.content_retention_repository import (
    ContentRetentionPermissionRepository,
)
from worldscope.ingestion.access_policy import SourcePolicyValidator
from worldscope.ingestion.article.content_extractor import (
    ArticleContentExtractor,
    ContentExtractionError,
)
from worldscope.ingestion.article.retrieval_models import (
    ArticleRetrievalResult,
)
from worldscope.ingestion.robots_checker import RobotsChecker
from worldscope.ingestion.rss.deduplication import ArticleDeduplicator
from worldscope.ingestion.secure_http.client import (
    SecureHTTPClient,
    SecureHTTPError,
)
from worldscope.ingestion.secure_http.connection import SecureHTTPConfig
from worldscope.ingestion.source_registry import SourceRegistry

SUPPORTED_HTML_TYPES = {
    "text/html",
    "application/xhtml+xml",
}

SUPPORTED_TEXT_TYPES = {
    "text/plain",
}

SUPPORTED_CONTENT_TYPES = SUPPORTED_HTML_TYPES | SUPPORTED_TEXT_TYPES


class ArticleRetrievalService:
    """Safely retrieves and persists authorized article full text."""

    def __init__(
        self,
        source_registry: SourceRegistry,
        policy_validator: SourcePolicyValidator,
        retention_repository: ContentRetentionPermissionRepository,
        robots_checker: RobotsChecker,
        article_repository: ArticleRepository,
        content_extractor: ArticleContentExtractor | None = None,
        http_client: SecureHTTPClient | None = None,
    ):
        dependencies = {
            "source_registry": (source_registry, SourceRegistry),
            "policy_validator": (
                policy_validator,
                SourcePolicyValidator,
            ),
            "retention_repository": (
                retention_repository,
                ContentRetentionPermissionRepository,
            ),
            "robots_checker": (robots_checker, RobotsChecker),
            "article_repository": (
                article_repository,
                ArticleRepository,
            ),
        }

        for name, (value, expected_type) in dependencies.items():
            if not isinstance(value, expected_type):
                raise TypeError(f"{name} must be a {expected_type.__name__} instance.")

        if content_extractor is not None and not isinstance(
            content_extractor,
            ArticleContentExtractor,
        ):
            raise TypeError("content_extractor must be an ArticleContentExtractor.")

        if http_client is not None and not isinstance(
            http_client,
            SecureHTTPClient,
        ):
            raise TypeError("http_client must be a SecureHTTPClient.")

        self.source_registry = source_registry
        self.policy_validator = policy_validator
        self.retention_repository = retention_repository
        self.robots_checker = robots_checker
        self.article_repository = article_repository

        self.content_extractor = (
            content_extractor
            if content_extractor is not None
            else ArticleContentExtractor()
        )

        # Article retrieval must not follow cross-origin redirects.
        self.http_client = (
            http_client
            if http_client is not None
            else SecureHTTPClient(
                config=SecureHTTPConfig(
                    same_origin_redirects_only=True,
                )
            )
        )

        if self.http_client.config.same_origin_redirects_only is not True:
            raise ValueError("Article retrieval requires same-origin redirects only.")

    @staticmethod
    def _same_origin(first_url: str, second_url: str) -> bool:
        """Compare scheme, hostname and effective port."""

        first = urlsplit(first_url)
        second = urlsplit(second_url)

        if not first.hostname or not second.hostname:
            return False

        first_scheme = first.scheme.lower()
        second_scheme = second.scheme.lower()

        first_port = first.port or (443 if first_scheme == "https" else 80)

        second_port = second.port or (443 if second_scheme == "https" else 80)

        return (
            first_scheme == second_scheme
            and first.hostname.lower() == second.hostname.lower()
            and first_port == second_port
        )

    @staticmethod
    def _media_type(content_type: str | None) -> str | None:
        """Extract and validate the normalized media type."""

        if not isinstance(content_type, str) or not content_type.strip():
            return None

        raw_media_type = content_type.split(";", maxsplit=1)[0].strip()

        if "/" not in raw_media_type:
            return None

        message = Message()
        message["content-type"] = content_type

        media_type = message.get_content_type().lower()

        if media_type not in SUPPORTED_CONTENT_TYPES:
            return media_type

        return media_type

    @staticmethod
    def _decode_plain_text(
        content: bytes,
        content_type: str | None,
    ) -> str:
        """Decode plain text using its declared charset or UTF-8."""

        message = Message()

        if content_type:
            message["content-type"] = content_type

        charset = message.get_content_charset() or "utf-8"

        try:
            return content.decode(charset).strip()
        except (LookupError, UnicodeDecodeError) as error:
            raise ValueError("Plain-text response could not be decoded.") from error

    @staticmethod
    def _result(
        source_id: str,
        article_url: str,
        status: str,
        reason: str,
        final_url: str | None = None,
        content_type: str | None = None,
        retrieved_at_utc: datetime | None = None,
    ) -> ArticleRetrievalResult:
        """Create a validated retrieval result."""

        return ArticleRetrievalResult(
            source_id=source_id,
            article_url=article_url,
            status=status,
            reason=reason,
            final_url=final_url,
            content_type=content_type,
            retrieved_at_utc=retrieved_at_utc,
        )

    def retrieve(
        self,
        source_id: str,
        article_url: str,
    ) -> ArticleRetrievalResult:
        """Retrieve authorized article text and update an existing record."""

        # Step 1: Validate inputs.
        if not isinstance(source_id, str) or not source_id.strip():
            raise ValueError("Source ID cannot be empty.")

        if not isinstance(article_url, str) or not article_url.strip():
            raise ValueError("Article URL cannot be empty.")

        source_id = source_id.strip()
        article_url = article_url.strip()

        # Step 2: Normalize the URL using the existing RSS implementation.
        try:
            normalized_url = ArticleDeduplicator.normalize_url(article_url)
        except (TypeError, ValueError) as error:
            raise ValueError(f"Invalid article URL: {error}") from error

        parsed_article_url = urlsplit(article_url)

        if (
            parsed_article_url.username is not None
            or parsed_article_url.password is not None
        ):
            raise ValueError("Article URL cannot contain credentials.")

        # Step 3: Retrieve the registered source.
        try:
            source = self.source_registry.get_source(source_id)
        except KeyError:
            return self._result(
                source_id,
                article_url,
                "source_rejected",
                "The requested news source is not registered.",
            )

        # Step 4: Validate source-level policy.
        decision = self.policy_validator.validate(source)

        if not decision.allowed:
            return self._result(
                source_id,
                article_url,
                "source_rejected",
                decision.reason,
            )

        if not source.store_full_text or source.retention_mode != "full_text_permitted":
            return self._result(
                source_id,
                article_url,
                "source_rejected",
                "The source is not configured for full-text storage.",
            )

        # Step 5: Check initial full-text retention permission.
        permission_time = datetime.now(UTC)

        if not self.retention_repository.is_retention_allowed(
            source_id,
            "full_text",
            permission_time,
        ):
            return self._result(
                source_id,
                article_url,
                "retention_denied",
                "Current full-text retention permission is unavailable.",
            )

        # Step 6: Check robots authorization for the requested article.
        try:
            initial_robots_decision = self.robots_checker.check(
                source.base_url,
                article_url,
                source_id,
            )
        except (ValueError, TypeError) as error:
            return self._result(
                source_id,
                article_url,
                "robots_disallowed",
                f"Article URL failed robots validation: {error}",
            )

        if not initial_robots_decision.allowed:
            return self._result(
                source_id,
                article_url,
                "robots_disallowed",
                initial_robots_decision.reason,
            )

        # Step 7: Retrieve the article securely.
        try:
            response = self.http_client.fetch_response(article_url)
        except (SecureHTTPError, ValueError) as error:
            return self._result(
                source_id,
                article_url,
                "fetch_failed",
                f"Secure article retrieval failed: {error}",
            )

        retrieved_at = datetime.now(UTC)

        # Step 8: Validate final response origin.
        if not self._same_origin(article_url, response.final_url):
            return self._result(
                source_id,
                article_url,
                "response_rejected",
                "The final response URL belongs to a different origin.",
                final_url=response.final_url,
                content_type=response.content_type,
                retrieved_at_utc=retrieved_at,
            )

        # Step 9: Check robots authorization for the final URL.
        try:
            final_robots_decision = self.robots_checker.check(
                source.base_url,
                response.final_url,
                source_id,
            )
        except (ValueError, TypeError) as error:
            return self._result(
                source_id,
                article_url,
                "robots_disallowed",
                f"Final URL failed robots validation: {error}",
                final_url=response.final_url,
                content_type=response.content_type,
                retrieved_at_utc=retrieved_at,
            )

        if not final_robots_decision.allowed:
            return self._result(
                source_id,
                article_url,
                "robots_disallowed",
                final_robots_decision.reason,
                final_url=response.final_url,
                content_type=response.content_type,
                retrieved_at_utc=retrieved_at,
            )

        # Step 10: Validate response content type.
        media_type = self._media_type(response.content_type)

        if media_type not in SUPPORTED_CONTENT_TYPES:
            return self._result(
                source_id,
                article_url,
                "unsupported_content",
                (f"Unsupported article media type: {media_type or 'unknown'}."),
                final_url=response.final_url,
                content_type=response.content_type,
                retrieved_at_utc=retrieved_at,
            )

        # Step 11: Extract readable article content.
        try:
            if media_type in SUPPORTED_HTML_TYPES:
                _, full_text = self.content_extractor.extract(response.content)

            else:
                full_text = self._decode_plain_text(
                    response.content,
                    response.content_type,
                )

                if not full_text:
                    raise ValueError(
                        "Plain-text response contains no readable content."
                    )

                if len(full_text) > self.content_extractor.max_content_chars:
                    raise ContentExtractionError(
                        "Extracted article content exceeds the configured size limit."
                    )

        except (
            ContentExtractionError,
            ValueError,
            UnicodeError,
        ) as error:
            return self._result(
                source_id,
                article_url,
                "extraction_failed",
                str(error),
                final_url=response.final_url,
                content_type=response.content_type,
                retrieved_at_utc=retrieved_at,
            )

        # Step 12: Recheck retention permission immediately before saving.
        persistence_time = datetime.now(UTC)

        if not self.retention_repository.is_retention_allowed(
            source_id,
            "full_text",
            persistence_time,
        ):
            return self._result(
                source_id,
                article_url,
                "retention_denied",
                "Full-text retention permission was revoked before persistence.",
                final_url=response.final_url,
                content_type=response.content_type,
                retrieved_at_utc=retrieved_at,
            )

        # Step 13: Update only an existing article record.
        try:
            updated = self.article_repository.update_article_full_text(
                normalized_url,
                full_text,
            )
        except (sqlite3.Error, ValueError, TypeError, OSError) as error:
            return self._result(
                source_id,
                article_url,
                "persistence_failed",
                f"Unable to persist article text: {error}",
                final_url=response.final_url,
                content_type=response.content_type,
                retrieved_at_utc=retrieved_at,
            )

        if not updated:
            return self._result(
                source_id,
                article_url,
                "persistence_failed",
                "No existing article record matched the normalized URL.",
                final_url=response.final_url,
                content_type=response.content_type,
                retrieved_at_utc=retrieved_at,
            )

        # Step 14: Return successful retrieval result.
        return self._result(
            source_id,
            article_url,
            "retrieved",
            "Article text was retrieved and persisted successfully.",
            final_url=response.final_url,
            content_type=response.content_type,
            retrieved_at_utc=retrieved_at,
        )
