
from urllib.parse import (
    parse_qsl,
    urlencode,
    urlsplit,
    urlunsplit,
)

TRACKING_PARAMETERS = {
    "fbclid",
    "gclid",
    "mc_cid",
    "mc_eid",
}

TRACKING_PREFIXES = (
    "utm_",
)


class ArticleDeduplicator:
    """Detects duplicate RSS articles using normalized URLs."""

    def __init__(self):
        self._seen_urls: set[str] = set()

    @staticmethod
    def normalize_url(article_url: str) -> str:
        """Normalize an article URL for duplicate comparison."""

        if not isinstance(article_url, str) or not article_url.strip():
            raise ValueError("Article URL cannot be empty.")

        parsed = urlsplit(article_url.strip())

        if parsed.scheme.lower() not in {"http", "https"}:
            raise ValueError("Only HTTP and HTTPS URLs are supported.")

        if not parsed.hostname:
            raise ValueError("Article URL must contain a hostname.")

        scheme = parsed.scheme.lower()
        hostname = parsed.hostname.lower()

        if ":" in hostname and not hostname.startswith("["):
            hostname = f"[{hostname}]"

        port = parsed.port

        if port is not None and not (
            (scheme == "http" and port == 80)
            or (scheme == "https" and port == 443)
):
            hostname = f"{hostname}:{port}"

        path = parsed.path or "/"

        if path != "/":
            path = path.rstrip("/") or "/"

        query_parameters = [
            (key, value)
            for key, value in parse_qsl(
                parsed.query,
                keep_blank_values=True,
            )
            if key.lower() not in TRACKING_PARAMETERS
            and not key.lower().startswith(TRACKING_PREFIXES)
        ]

        normalized_query = urlencode(query_parameters)

        return urlunsplit(
            (
                scheme,
                hostname,
                path,
                normalized_query,
                "",
            )
        )

    def is_duplicate(self, article_url: str) -> bool:
        """Return True if the URL has already been processed."""

        normalized_url = self.normalize_url(article_url)

        if normalized_url in self._seen_urls:
            return True

        self._seen_urls.add(normalized_url)
        return False

    def reset(self) -> None:
        """Clear the in-memory URL history."""

        self._seen_urls.clear()

    def count(self) -> int:
        """Return the number of unique URLs processed."""

        return len(self._seen_urls)
