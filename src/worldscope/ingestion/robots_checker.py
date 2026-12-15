
import hashlib
from dataclasses import dataclass
from time import monotonic
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler
from urllib.robotparser import RobotFileParser

from worldscope.database.robots_audit_repository import (
    RobotsAuditRepository,
)
from worldscope.ingestion.robots_audit import (
    RobotsAuditRecord,
    create_audit_timestamp,
)
from worldscope.ingestion.secure_http.client import (
    SecureHTTPClient,
    SecureHTTPError,
)
from worldscope.ingestion.secure_http.connection import (
    SecureHTTPConfig,
)

WORLD_SCOPE_USER_AGENT = (
    "WorldScopeBot/0.1 "
    "(+https://github.com/jatinkumar-creator/WorldScope-AI)"
)

REQUEST_TIMEOUT_SECONDS = 10
DEFAULT_CACHE_TTL_SECONDS = 3600

REDIRECT_STATUS_CODES = {301, 302, 303, 307, 308}


@dataclass(frozen=True)
class RobotsDecision:
    """Represents the result of a robots.txt access check."""

    allowed: bool
    status: str
    reason: str
    audit_record: RobotsAuditRecord | None = None


class SameOriginRedirectHandler(HTTPRedirectHandler):
    """Legacy compatibility helper for same-origin redirect checks."""

    def redirect_request(
        self,
        request,
        response,
        code,
        message,
        headers,
        new_url,
    ):
        original_origin = RobotsChecker._get_origin(
            request.full_url
        )
        redirect_origin = RobotsChecker._get_origin(new_url)

        if original_origin != redirect_origin:
            return None

        return super().redirect_request(
            request,
            response,
            code,
            message,
            headers,
            new_url,
        )


class RobotsChecker:
    """Checks crawler access using a publisher's robots.txt rules."""

    def __init__(
        self,
        user_agent: str = WORLD_SCOPE_USER_AGENT,
        timeout: int = REQUEST_TIMEOUT_SECONDS,
        cache_ttl_seconds: int = DEFAULT_CACHE_TTL_SECONDS,
        audit_repository: RobotsAuditRepository | None = None,
    ):
        if not isinstance(user_agent, str) or not user_agent.strip():
            raise ValueError("User agent cannot be empty.")

        if (
            not isinstance(timeout, int)
            or isinstance(timeout, bool)
            or timeout <= 0
        ):
            raise ValueError("Timeout must be a positive integer.")

        if (
            not isinstance(cache_ttl_seconds, int)
            or isinstance(cache_ttl_seconds, bool)
            or cache_ttl_seconds <= 0
        ):
            raise ValueError("Cache TTL must be a positive integer.")

        if (
            audit_repository is not None
            and not isinstance(audit_repository, RobotsAuditRepository)
        ):
            raise TypeError(
                "audit_repository must be a RobotsAuditRepository instance."
            )

        self.user_agent = user_agent
        self.timeout = timeout
        self.cache_ttl_seconds = cache_ttl_seconds
        self.audit_repository = audit_repository

        # Use the shared secure HTTP infrastructure.
        # Both connection and read timeouts preserve the existing
        # RobotsChecker timeout configuration.
        http_config = SecureHTTPConfig(
            user_agent=self.user_agent,
            connect_timeout_seconds=self.timeout,
            read_timeout_seconds=self.timeout,
            same_origin_redirects_only=True,
        )

        self.http_client = SecureHTTPClient(config=http_config)

        # Cache format:
        # {
        #   origin: (
        #       parsed_rules,
        #       expiration_time,
        #       http_status,
        #       content_hash,
        #       robots_url
        #   )
        # }
        self._cache = {}

    @staticmethod
    def _get_origin(url: str) -> tuple:
        """Return the scheme, hostname and port of a URL."""

        parsed = urlparse(url)

        default_port = 443 if parsed.scheme == "https" else 80
        port = parsed.port or default_port

        return (
            parsed.scheme.lower(),
            parsed.hostname.lower() if parsed.hostname else None,
            port,
        )

    @staticmethod
    def _get_robots_url(website_url: str) -> str:
        """Build the robots.txt URL for a website."""

        website = urlparse(website_url)

        return f"{website.scheme}://{website.netloc}/robots.txt"

    def _get_cached_parser(self, origin: tuple):
        """Return cached robots rules and metadata if valid."""

        cached_entry = self._cache.get(origin)

        if cached_entry is None:
            return None

        parser, expires_at, status, content_hash, robots_url = (
            cached_entry
        )

        if monotonic() >= expires_at:
            del self._cache[origin]
            return None

        return parser, status, content_hash, robots_url

    def _fetch_robots(
        self,
        website_url: str,
    ) -> tuple[RobotFileParser | None, RobotsDecision | None, dict]:
        """Fetch robots.txt securely and cache successful responses."""

        origin = self._get_origin(website_url)
        robots_url = self._get_robots_url(website_url)

        cached_entry = self._get_cached_parser(origin)

        if cached_entry is not None:
            parser, status, content_hash, cached_url = cached_entry

            metadata = {
                "robots_url": cached_url,
                "http_status": status,
                "content_sha256": content_hash,
            }

            return parser, None, metadata

        try:
            response = self.http_client.fetch_response(robots_url)

            status_code = response.status_code

            # RobotsChecker requires exactly HTTP 200.
            if status_code != 200:
                metadata = {
                    "robots_url": robots_url,
                    "http_status": status_code,
                    "content_sha256": None,
                }

                return None, RobotsDecision(
                    allowed=False,
                    status="http_error",
                    reason=f"Unexpected HTTP status: {status_code}.",
                ), metadata

            # Defense in depth: verify the final URL's origin.
            if self._get_origin(response.final_url) != origin:
                metadata = {
                    "robots_url": robots_url,
                    "http_status": status_code,
                    "content_sha256": None,
                }

                return None, RobotsDecision(
                    allowed=False,
                    status="redirect_rejected",
                    reason=(
                        "robots.txt redirected to a different origin."
                    ),
                ), metadata

            content = response.content

        except (SecureHTTPError, ValueError) as error:
            status_code = (
                error.status_code
                if isinstance(error, SecureHTTPError)
                else None
            )

            if status_code in REDIRECT_STATUS_CODES:
                status = "redirect_rejected"
                reason = "robots.txt redirect was rejected."

            elif status_code is not None:
                status = "http_error"
                reason = f"robots.txt returned HTTP {status_code}."

            else:
                status = "unavailable"
                reason = (
                    f"Could not retrieve robots.txt: {error}."
                )

            metadata = {
                "robots_url": robots_url,
                "http_status": status_code,
                "content_sha256": None,
            }

            return None, RobotsDecision(
                allowed=False,
                status=status,
                reason=reason,
            ), metadata

        # Calculate the SHA-256 hash of the retrieved robots.txt.
        content_hash = hashlib.sha256(content).hexdigest()

        # Parse robots.txt rules.
        parser = RobotFileParser()
        parser.set_url(robots_url)
        parser.parse(
            content.decode(
                "utf-8",
                errors="replace",
            ).splitlines()
        )

        # Cache only successfully retrieved HTTP 200 responses.
        expires_at = monotonic() + self.cache_ttl_seconds

        self._cache[origin] = (
            parser,
            expires_at,
            status_code,
            content_hash,
            robots_url,
        )

        metadata = {
            "robots_url": robots_url,
            "http_status": status_code,
            "content_sha256": content_hash,
        }

        return parser, None, metadata

    def _create_audit_record(
        self,
        source_id: str,
        metadata: dict,
    ) -> RobotsAuditRecord:
        """Create an audit record for a robots.txt check."""

        return RobotsAuditRecord(
            source_id=source_id,
            robots_url=metadata["robots_url"],
            checked_at_utc=create_audit_timestamp(),
            http_status=metadata["http_status"],
            content_sha256=metadata["content_sha256"],
        )

    def check(
        self,
        website_url: str,
        target_url: str,
        source_id: str | None = None,
    ) -> RobotsDecision:
        """Check access and persist the resulting audit record."""

        if not isinstance(website_url, str) or not website_url.strip():
            raise ValueError("Website URL cannot be empty.")

        if not isinstance(target_url, str) or not target_url.strip():
            raise ValueError("Target URL cannot be empty.")

        website = urlparse(website_url)
        target = urlparse(target_url)

        if (
            website.scheme not in {"http", "https"}
            or not website.hostname
            or website.username is not None
            or website.password is not None
        ):
            raise ValueError("Invalid website URL.")

        if (
            target.scheme not in {"http", "https"}
            or not target.hostname
            or target.username is not None
            or target.password is not None
        ):
            raise ValueError("Invalid target URL.")

        origin = self._get_origin(website_url)

        if origin != self._get_origin(target_url):
            raise ValueError(
                "Target URL must belong to the supplied website."
            )

        audit_source_id = source_id or website.hostname

        if (
            not isinstance(audit_source_id, str)
            or not audit_source_id.strip()
        ):
            raise ValueError("Source ID cannot be empty.")

        parser, error_decision, metadata = self._fetch_robots(
            website_url
        )

        audit_record = self._create_audit_record(
            audit_source_id.strip(),
            metadata,
        )

        # Persist the audit record if a repository was provided.
        if self.audit_repository is not None:
            self.audit_repository.save_audit_record(audit_record)

        if error_decision is not None:
            return RobotsDecision(
                allowed=error_decision.allowed,
                status=error_decision.status,
                reason=error_decision.reason,
                audit_record=audit_record,
            )

        allowed = parser.can_fetch(
            self.user_agent,
            target_url,
        )

        if not allowed:
            return RobotsDecision(
                allowed=False,
                status="disallowed",
                reason="robots.txt rules disallow this URL.",
                audit_record=audit_record,
            )

        return RobotsDecision(
            allowed=True,
            status="allowed",
            reason="robots.txt rules allow this URL.",
            audit_record=audit_record,
        )
