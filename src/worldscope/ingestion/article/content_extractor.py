
import re

from bs4 import BeautifulSoup, NavigableString, Tag


class ContentExtractionError(Exception):
    """Raised when readable article content cannot be extracted."""


class ArticleContentExtractor:
    """Extract readable article content from HTML documents."""

    REMOVABLE_ELEMENTS = (
        "script",
        "style",
        "noscript",
        "iframe",
        "svg",
        "nav",
        "header",
        "footer",
        "aside",
        "form",
        "button",
        "input",
        "select",
        "textarea",
    )

    CONTENT_ELEMENTS = (
        "h1", "h2", "h3", "h4", "h5", "h6",
        "p", "blockquote", "li",
    )

    def __init__(
        self,
        max_html_bytes: int = 2 * 1024 * 1024,
        max_content_chars: int = 500_000,
    ):
        if (
            not isinstance(max_html_bytes, int)
            or isinstance(max_html_bytes, bool)
            or max_html_bytes <= 0
        ):
            raise ValueError("max_html_bytes must be a positive integer.")

        if (
            not isinstance(max_content_chars, int)
            or isinstance(max_content_chars, bool)
            or max_content_chars <= 0
        ):
            raise ValueError(
                "max_content_chars must be a positive integer."
            )

        self.max_html_bytes = max_html_bytes
        self.max_content_chars = max_content_chars

    def extract(self, html: bytes | str) -> tuple[str, str]:
        """Return the page title and readable article text."""

        if not isinstance(html, (bytes, str)):
            raise TypeError("HTML content must be bytes or a string.")

        if not html:
            raise ValueError("HTML content cannot be empty.")

        if isinstance(html, bytes):
            html_size = len(html)
        else:
            html_size = len(html.encode("utf-8"))

        if html_size > self.max_html_bytes:
            raise ContentExtractionError(
                "HTML input exceeds the configured size limit."
            )

        try:
            soup = BeautifulSoup(html, "html.parser")
        except Exception as error:
            raise ContentExtractionError(
                "Unable to parse HTML content."
            ) from error

        for element in soup.find_all(self.REMOVABLE_ELEMENTS):
            element.decompose()

        title = ""
        if soup.title:
            title = soup.title.get_text(" ", strip=True)

        article_container = (
            soup.find("article")
            or soup.find("main")
            or soup.body
            or soup
        )

        if not isinstance(article_container, Tag):
            raise ContentExtractionError(
                "No usable HTML content container was found."
            )

        content_parts = []

        for element in article_container.find_all(self.CONTENT_ELEMENTS):
            # Avoid duplicating text already extracted from a blockquote.
            if element.find_parent("blockquote"):
                continue

            # Avoid duplicating nested list content.
            if element.name == "li":
                text = self._extract_list_item_text(element)
                if text:
                    parent_list = element.find_parent(["ol", "ul"])
                    marker = self._get_list_marker(
                        element,
                        parent_list,
                    )
                    content_parts.append(f"{marker} {text}")
                continue

            text = element.get_text(" ", strip=True)

            if text:
                content_parts.append(text)

        content = "\n\n".join(content_parts)
        content = re.sub(r"[ \t]+", " ", content)
        content = re.sub(r"\n{3,}", "\n\n", content)
        content = content.strip()

        if not content:
            raise ContentExtractionError(
                "No readable article body was found."
            )

        if len(content) > self.max_content_chars:
            raise ContentExtractionError(
                "Extracted article content exceeds the configured size limit."
            )

        return title, content

    @staticmethod
    def _extract_list_item_text(element: Tag) -> str:
        """Extract list item text without including nested lists."""

        parts = []

        for descendant in element.descendants:
            if isinstance(descendant, Tag) and descendant.name in ("ul", "ol"):
             break

            if isinstance(descendant, NavigableString):
                parts.append(str(descendant))

        return " ".join(" ".join(parts).split())

    @staticmethod
    def _get_list_marker(element: Tag, parent_list: Tag | None) -> str:
        """Return a readable list marker."""

        if parent_list and parent_list.name == "ol":
            siblings = parent_list.find_all("li", recursive=False)
            position = siblings.index(element) + 1
            return f"{position}."

        return "•"
