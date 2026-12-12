
from urllib.parse import urlsplit


def validate_feed_url(feed_url: str) -> str:
    """
    Validate the basic structure of an RSS or Atom feed URL.

    This performs syntax validation only. It does not establish
    that the destination is safe to access over the network.
    """

    if not isinstance(feed_url, str):
        raise TypeError("Feed URL must be a string.")

    feed_url = feed_url.strip()

    if not feed_url:
        raise ValueError("Feed URL cannot be empty.")

    if any(character.isspace() for character in feed_url):
        raise ValueError("Feed URL cannot contain whitespace.")

    try:
        parsed = urlsplit(feed_url)

        # Accessing port also detects malformed port values.
        _ = parsed.port

    except ValueError as error:
        raise ValueError("Feed URL is malformed.") from error

    if parsed.scheme and parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError("Feed URL must use HTTP or HTTPS.")

    if not parsed.hostname:
        raise ValueError("Feed URL must contain a hostname.")

    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Feed URL cannot contain credentials.")

    if parsed.port is not None and not 1 <= parsed.port <= 65535:
        raise ValueError("Feed URL contains an invalid port.")

    return feed_url
