
from dataclasses import dataclass
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import (
    HTTPRedirectHandler,
    Request,
    build_opener,
)
from urllib.robotparser import RobotFileParser

WORLD_SCOPE_USER_AGENT = (
    "WorldScopeBot/0.1 "
    "(+https://github.com/jatinkumar-creator/WorldScope-AI)"
)
REQUEST_TIMEOUT_SECONDS = 10
DEFAULT_CACHE_TTL_SECONDS = 3600


@dataclass(frozen=True)
class RobotsDecision:
    """Represents the result of a robots.txt access check."""

    allowed: bool
    status: str
    reason: str


class SameOriginRedirectHandler(HTTPRedirectHandler):
    """Reject redirects to a different origin."""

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

        self.user_agent = user_agent
        self.timeout = timeout
        self.cache_ttl_seconds = cache_ttl_seconds

        # Cache format:
        # {origin: (parsed_robots_rules, expiration_time)}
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

    def _get_cached_parser(self, origin: tuple):
        """Return cached robots rules if they have not expired."""

        cached_entry = self._cache.get(origin)

        if cached_entry is None:
            return None

        parser, expires_at = cached_entry

        if monotonic() >= expires_at:
            del self._cache[origin]
            return None

        return parser

    def _fetch_robots(
        self,
        website_url: str,
    ) -> tuple[RobotFileParser | None, RobotsDecision | None]:
        """Fetch and parse robots.txt, caching successful responses."""

        origin = self._get_origin(website_url)

        cached_parser = self._get_cached_parser(origin)

        if cached_parser is not None:
            return cached_parser, None

        website = urlparse(website_url)

        robots_url = (
            f"{website.scheme}://{website.netloc}/robots.txt"
        )

        request = Request(
            robots_url,
            headers={"User-Agent": self.user_agent},
        )

        opener = build_opener(SameOriginRedirectHandler())

        try:
            with opener.open(
                request,
                timeout=self.timeout,
            ) as response:
                status_code = response.status
                final_url = response.geturl()

                if status_code != 200:
                    return None, RobotsDecision(
                        allowed=False,
                        status="http_error",
                        reason=f"Unexpected HTTP status: {status_code}.",
                    )

                if self._get_origin(final_url) != origin:
                    return None, RobotsDecision(
                        allowed=False,
                        status="redirect_rejected",
                        reason=(
                            "robots.txt redirected to a different origin."
                        ),
                    )

                content = response.read().decode(
                    "utf-8",
                    errors="replace",
                )

        except HTTPError as error:
            if error.code in {301, 302, 303, 307, 308}:
                return None, RobotsDecision(
                    allowed=False,
                    status="redirect_rejected",
                    reason="robots.txt redirect was rejected.",
                )

            return None, RobotsDecision(
                allowed=False,
                status="http_error",
                reason=f"robots.txt returned HTTP {error.code}.",
            )

        except (TimeoutError, URLError, OSError) as error:
            return None, RobotsDecision(
                allowed=False,
                status="unavailable",
                reason=f"Could not retrieve robots.txt: {error}.",
            )

        parser = RobotFileParser()
        parser.set_url(robots_url)
        parser.parse(content.splitlines())

        expires_at = monotonic() + self.cache_ttl_seconds

        self._cache[origin] = (parser, expires_at)

        return parser, None

    def check(
        self,
        website_url: str,
        target_url: str,
    ) -> RobotsDecision:
        """Check whether a crawler can access a target URL."""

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

        parser, error_decision = self._fetch_robots(website_url)

        if error_decision is not None:
            return error_decision

        allowed = parser.can_fetch(
            self.user_agent,
            target_url,
        )

        if not allowed:
            return RobotsDecision(
                allowed=False,
                status="disallowed",
                reason="robots.txt rules disallow this URL.",
            )

        return RobotsDecision(
            allowed=True,
            status="allowed",
            reason="robots.txt rules allow this URL.",
        )
