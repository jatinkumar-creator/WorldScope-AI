
from dataclasses import dataclass
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser


@dataclass(frozen=True)
class RobotsDecision:
    """Represents the result of a robots.txt access check."""

    allowed: bool
    status: str
    reason: str


class RobotsChecker:
    """Checks crawler access using a publisher's robots.txt rules."""

    def check(
        self,
        website_url: str,
        target_url: str,
        user_agent: str,
    ) -> RobotsDecision:
        """Check whether a crawler can access a target URL."""

        if not isinstance(website_url, str) or not website_url.strip():
            raise ValueError("Website URL cannot be empty.")

        if not isinstance(target_url, str) or not target_url.strip():
            raise ValueError("Target URL cannot be empty.")

        if not isinstance(user_agent, str) or not user_agent.strip():
            raise ValueError("User agent cannot be empty.")

        website = urlparse(website_url)
        target = urlparse(target_url)

        if (
            website.scheme not in {"http", "https"}
            or not website.netloc
        ):
            raise ValueError("Invalid website URL.")

        if (
            target.scheme not in {"http", "https"}
            or not target.netloc
        ):
            raise ValueError("Invalid target URL.")

        if (
            website.scheme != target.scheme
            or website.netloc.lower() != target.netloc.lower()
        ):
            raise ValueError(
                "Target URL must belong to the supplied website."
            )

        robots_url = (
            f"{website.scheme}://{website.netloc}/robots.txt"
        )

        parser = RobotFileParser()
        parser.set_url(robots_url)

        try:
            parser.read()
        except OSError:
            return RobotsDecision(
                allowed=False,
                status="unavailable",
                reason="Could not retrieve robots.txt.",
            )

        if not parser.mtime():
            return RobotsDecision(
                allowed=False,
                status="unavailable",
                reason="robots.txt could not be verified.",
            )

        allowed = parser.can_fetch(user_agent, target_url)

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
