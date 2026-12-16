
from datetime import UTC, datetime
from urllib.parse import urlsplit

from worldscope.database.article_models import StoredArticle
from worldscope.database.article_repository import ArticleRepository
from worldscope.database.content_retention_repository import (
    ContentRetentionPermissionRepository,
)
from worldscope.ingestion.access_policy import SourcePolicyValidator
from worldscope.ingestion.api_connectors.models import APIEndpoint
from worldscope.ingestion.api_connectors.response_parser import (
    APIResponseParseError,
    parse_api_response,
)
from worldscope.ingestion.robots_checker import RobotsChecker
from worldscope.ingestion.rss.deduplication import ArticleDeduplicator
from worldscope.ingestion.secure_http.client import (
    SecureHTTPClient,
    SecureHTTPError,
)
from worldscope.ingestion.source_registry import SourceRegistry


class APICollectionError(Exception):
    """Raised when an API endpoint cannot be collected."""


class APICollectionPolicyError(APICollectionError):
    """Raised when an API endpoint fails collection policy checks."""


class APICollectionService:
    """Collects articles from approved public JSON API endpoints."""

    def __init__(
        self,
        source_registry: SourceRegistry,
        policy_validator: SourcePolicyValidator,
        http_client: SecureHTTPClient,
        robots_checker: RobotsChecker,
        deduplicator: ArticleDeduplicator | None = None,
        article_repository: ArticleRepository | None = None,
        retention_repository: (
            ContentRetentionPermissionRepository | None
        ) = None,
    ):
        if not isinstance(source_registry, SourceRegistry):
            raise TypeError(
                "source_registry must be a SourceRegistry."
            )

        if not isinstance(policy_validator, SourcePolicyValidator):
            raise TypeError(
                "policy_validator must be a SourcePolicyValidator."
            )

        if not isinstance(http_client, SecureHTTPClient):
            raise TypeError(
                "http_client must be a SecureHTTPClient."
            )

        if not isinstance(robots_checker, RobotsChecker):
            raise TypeError(
                "robots_checker must be a RobotsChecker."
            )

        if deduplicator is not None and not isinstance(
            deduplicator,
            ArticleDeduplicator,
        ):
            raise TypeError(
                "deduplicator must be an ArticleDeduplicator or None."
            )

        if article_repository is not None and not isinstance(
            article_repository,
            ArticleRepository,
        ):
            raise TypeError(
                "article_repository must be an ArticleRepository or None."
            )

        if retention_repository is not None and not isinstance(
            retention_repository,
            ContentRetentionPermissionRepository,
        ):
            raise TypeError(
                "retention_repository must be a "
                "ContentRetentionPermissionRepository or None."
            )

        if (
            article_repository is not None
            and retention_repository is None
        ):
            raise ValueError(
                "A retention repository is required when "
                "article persistence is enabled."
            )

        self.source_registry = source_registry
        self.policy_validator = policy_validator
        self.http_client = http_client
        self.robots_checker = robots_checker

        self.deduplicator = (
            deduplicator
            if deduplicator is not None
            else ArticleDeduplicator()
        )

        self.article_repository = article_repository
        self.retention_repository = retention_repository

    @staticmethod
    def _get_origin(url: str) -> tuple[str, str, int]:
        """Return a normalized URL origin."""

        parsed = urlsplit(url)

        scheme = parsed.scheme.lower()
        hostname = parsed.hostname.lower() if parsed.hostname else ""
        port = parsed.port or (443 if scheme == "https" else 80)

        return scheme, hostname, port

    @staticmethod
    def _is_json_content_type(content_type: str | None) -> bool:
        """Check whether the response declares a JSON media type."""

        if not isinstance(content_type, str):
            return False

        media_type = content_type.split(";", maxsplit=1)[0].strip().lower()

        return (
            media_type == "application/json"
            or (
                media_type.startswith("application/")
                and media_type.endswith("+json")
            )
        )

    def collect_endpoint(self, endpoint: APIEndpoint):
        """Collect, deduplicate, and optionally persist API articles."""

        if not isinstance(endpoint, APIEndpoint):
            raise TypeError("endpoint must be an APIEndpoint instance.")

        if not endpoint.enabled:
            raise APICollectionError("The API endpoint is disabled.")

        # Step 1: Retrieve the registered publisher.
        try:
            source = self.source_registry.get_source(endpoint.source_id)
        except KeyError as error:
            raise APICollectionPolicyError(
                f"Unknown source '{endpoint.source_id}'."
            ) from error

        # Step 2: Verify the endpoint belongs to an API source.
        if source.collection_method != "api":
            raise APICollectionPolicyError(
                "The registered source is not configured for API collection."
            )

        # Step 3: Validate the publisher's collection policy.
        decision = self.policy_validator.validate(source)

        if not decision.allowed:
            raise APICollectionPolicyError(decision.reason)

        # Step 4: Enforce the registered publisher origin.
        approved_origin = self._get_origin(source.base_url)
        endpoint_origin = self._get_origin(endpoint.endpoint_url)

        if endpoint_origin != approved_origin:
            raise APICollectionPolicyError(
                "API endpoint does not belong to the registered source origin."
            )

        # Step 5: Check robots.txt authorization for this endpoint.
        if source.robots_check_required:
            robots_decision = self.robots_checker.check(
                source.base_url,
                endpoint.endpoint_url,
                source.source_id,
            )

            if not robots_decision.allowed:
                raise APICollectionPolicyError(
                    f"Robots policy denied API collection: "
                    f"{robots_decision.reason}"
                )

        # Step 6: Fetch the JSON response securely.
        try:
            response = self.http_client.fetch_response(
                endpoint.endpoint_url
            )
        except (SecureHTTPError, ValueError) as error:
            raise APICollectionError(
                f"Unable to fetch API endpoint "
                f"'{endpoint.endpoint_id}': {error}"
            ) from error

        # Step 7: Require HTTP 200.
        if response.status_code != 200:
            raise APICollectionError(
                f"API endpoint returned HTTP {response.status_code}."
            )

        # Step 8: Reject cross-origin redirects.
        if self._get_origin(response.final_url) != approved_origin:
            raise APICollectionPolicyError(
                "API endpoint redirected outside the registered source origin."
            )

        # Step 9: Require an explicit JSON content type.
        if not self._is_json_content_type(response.content_type):
            raise APICollectionError(
                "API endpoint did not return a supported JSON content type."
            )

        # Step 10: Parse the response.
        try:
            articles = parse_api_response(
                response.content,
                endpoint,
            )
        except APIResponseParseError as error:
            raise APICollectionError(
                f"Unable to parse API response: {error}"
            ) from error

        
        # Step 11: Check retention permissions before updating deduplication
        # history. A denied article must remain eligible for a future retry.
        metadata_allowed = False
        excerpt_allowed = False

        persistence_enabled = (
            self.article_repository is not None
            and self.retention_repository is not None
        )

        if persistence_enabled:
            collection_time = datetime.now(UTC)

            metadata_allowed = (
                self.retention_repository.is_retention_allowed(
                    source.source_id,
                    "metadata",
                    collection_time,
                )
            )

            excerpt_allowed = (
                source.store_excerpt
                and self.retention_repository.is_retention_allowed(
                    source.source_id,
                    "excerpt",
                    collection_time,
                )
            )

        # Step 12: Filter duplicate article URLs.
        unique_articles = []
        response_seen_urls = set()

        try:
            for article in articles:
                normalized_url = self.deduplicator.normalize_url(
                    article.article_url
                )

                # Remove duplicates within the current API response.
                if normalized_url in response_seen_urls:
                    continue

                response_seen_urls.add(normalized_url)

                # When persistence is denied, do not permanently mark the
                # URL as seen. It may become eligible after approval.
                if ((not persistence_enabled or metadata_allowed)
                    and self.deduplicator.is_duplicate(article.article_url)):
                        continue

                unique_articles.append(article)

        except ValueError as error:
            raise APICollectionError(
                f"API response contains an invalid article URL: {error}"
            ) from error

        # Step 13: Persist only independently authorized content.
        if persistence_enabled and metadata_allowed:
            for article in unique_articles:
                stored_article = StoredArticle(
                    source_id=article.source_id,
                    title=article.title,
                    article_url=article.article_url,
                    normalized_url=self.deduplicator.normalize_url(
                        article.article_url
                    ),
                    published_at_utc=article.published_at,
                    author=article.author,
                    summary=(
                        article.summary if excerpt_allowed else None
                    ),
                    collected_at_utc=collection_time,
                )

                self.article_repository.save_article_if_new(
                    stored_article
                )

        return unique_articles

